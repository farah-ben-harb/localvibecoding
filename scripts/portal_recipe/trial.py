"""Recette isolée à la demande. Mode administratif par défaut, quotas sur option."""

import json
import logging
import os
import secrets
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import psutil
import yaml

from portal.app import create_app
from portal.keys import recover_after_restart
from portal.litellm import LiteLLMClient
from portal.store import MODELS, Store, add_user

from .channels import PORTAL, Channels, Service, certificate
from .cluster import ROOT, Abort, Cluster, Guard, check_ports, listeners
from .fixture import Fixture

CONFIG = """model_list:
  - model_name: local-qwen-1.7b
    litellm_params:
      model: openai/fixture-small
      api_base: http://127.0.0.1:11436/v1
      api_key: os.environ/TRIAL_PROVIDER
  - model_name: local-qwen-4b
    litellm_params:
      model: openai/fixture-large
      api_base: http://127.0.0.1:11436/v1
      api_key: os.environ/TRIAL_PROVIDER
general_settings:
  master_key: os.environ/LITELLM_MASTER_KEY
  background_health_checks: false
  disable_spend_logs: false
  disable_error_logs: true
  store_model_in_db: false
litellm_settings:
  telemetry: false
  turn_off_message_logging: true
  redact_user_api_key_info: true
  num_retries: 0
  request_timeout: 15
"""


def private_directory(root):
    if sys.platform == "linux":
        root.chmod(0o700)
        if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
            raise Abort("répertoire privé")
        return
    import win32api
    import win32con
    import win32security

    token = win32security.OpenProcessToken(
        win32api.GetCurrentProcess(), win32con.TOKEN_QUERY
    )
    sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    acl = win32security.ACL()
    acl.AddAccessAllowedAceEx(win32security.ACL_REVISION, 3, 0x1F01FF, sid)
    win32security.SetNamedSecurityInfo(
        str(root),
        win32security.SE_FILE_OBJECT,
        win32security.DACL_SECURITY_INFORMATION
        | win32security.PROTECTED_DACL_SECURITY_INFORMATION,
        None,
        None,
        acl,
        None,
    )


class Trial:
    def __init__(self, root, guard, *, quotas=False, redis_mode=False, local=False):
        self.local = local
        if local and (quotas or not redis_mode):
            raise Abort("profil local invalide")
        self.guard = guard
        self.initial_mib = guard.check() // 1024**2
        self.root = root
        self.cluster = Cluster(root, guard)
        self.workers = {}
        self.ready = set()
        self.coordination = None
        self.engine = None
        self.edge = None
        self.portal_origin = PORTAL
        self.services = []
        self.portal = None
        self.store = Store(root / "portal.sqlite3")
        self.master = "sk-" + secrets.token_hex(32)
        self.service = secrets.token_urlsafe(32)
        self.proof = secrets.token_urlsafe(32)
        self.provider = secrets.token_urlsafe(32)
        self.salt = secrets.token_hex(32)
        self.channels = Channels(guard, self.master, self.service, self.proof)
        if quotas:
            self.channels.fixture = Fixture(self.provider, guard)
        self.passwords = {
            login: secrets.token_urlsafe(24) for login in ("admin", "alpha", "beta")
        }
        self.channels.secrets.extend(
            [
                self.provider,
                self.salt,
                self.cluster.password,
                self.cluster.admin,
                *self.passwords.values(),
            ]
        )
        self.users = {}
        self.clients = []
        self.steps = []
        self.phase = "préparation"
        self.stop_file = root / "trial.stop"
        self.config = root / "proxy.yaml"
        config = (
            CONFIG.replace(
                "general_settings:", "general_settings:\n  proxy_batch_write_at: 4"
            )
            if quotas
            else CONFIG
        )
        if redis_mode:
            from .coordination import Coordination

            self.coordination = Coordination(self)
            from scripts.portal_runtime import local_profile

            profile = local_profile()
            if not local:
                self.channels.worker_ports = (4101, 4104)
                profile["model_list"] = yaml.safe_load(CONFIG)["model_list"]
                profile["litellm_settings"]["request_timeout"] = 15
            config = yaml.safe_dump(profile)
        self.config.write_text(config, encoding="utf-8")

    def record(self, step, status):
        self.steps.append([step, status])
        print(step, status, flush=True)

    def serve(self, app, port, tls=None):
        service = Service(app, port, self.guard, tls)
        self.services.append(service)
        service.start()
        return service

    def start_proxy(self):
        self.guard.check()
        self.stop_file.unlink(missing_ok=True)
        env = dict(
            self.cluster.env,
            CONFIG_FILE_PATH=str(self.config),
            LITELLM_MASTER_KEY=self.master,
            LITELLM_SALT_KEY=self.salt,
            TRIAL_CHANNEL=self.proof,
            TRIAL_STOP=str(self.stop_file),
            TRIAL_PROVIDER=self.provider,
            TRIAL_QUOTAS="1" if self.channels.fixture or self.local else "0",
            GRACEFUL_SHUTDOWN_TIMEOUT="8",
        )
        if self.coordination:
            env.update(self.coordination.options(), TRIAL_REDIS_MODE="1")
        for port in self.channels.worker_ports:
            self.guard.check()
            self.workers[port] = subprocess.Popen(
                [sys.executable, "-m", "scripts.portal_recipe.proxy"],
                cwd=ROOT,
                env=dict(env, TRIAL_PORT=str(port)),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        for port, process in self.workers.items():
            self.wait_ready(port, process)

    def wait_ready(self, port, process):
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}",
            trust_env=False,
            timeout=1,
            headers={"x-trial-channel": self.proof},
        ) as client:
            for _ in range(960):
                self.guard.check()
                if process.poll() is not None:
                    raise Abort("arrêt du proxy")
                try:
                    if client.get("/health/liveliness").status_code == 200:
                        self.ready.add(port)
                        self.record(f"LiteLLM {port}", 200)
                        return
                except httpx.TransportError:
                    pass
                time.sleep(0.25)
        raise Abort("démarrage du proxy")

    def stop_proxy(self):
        self.stop_file.touch()
        timeout = False
        for port, process in self.workers.items():
            if process.poll() is not None:
                continue
            if port not in self.ready and self.guard.low.is_set():
                process.kill()
            try:
                process.wait(timeout=25)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
                timeout = True
        self.workers.clear()
        self.ready.clear()
        if timeout:
            raise Abort("délai d’arrêt du proxy")

    def start_portal(self):
        self.guard.check()
        hosts = self.edge.hosts if self.edge else None
        self.gateway = LiteLLMClient(
            self.service, ca_file=self.public, public_hosts=hosts
        )
        if self.edge:
            self.portal_origin = self.gateway.portal_origin
        app = create_app(self.store, origin=self.portal_origin, gateway=self.gateway)
        recover_after_restart(self.store)
        self.portal = self.serve(app, 8766, self.tls)
        self.record("Portail 8766", 200)

    def start(self):
        if self.local and sys.platform == "linux":
            from .linux import Engine

            self.phase = "Ollama"
            self.engine = Engine(self)
            self.engine.start()
        self.phase = "cluster"
        self.cluster.setup()
        self.record("PostgreSQL 55433", "démarré")
        self.phase = "migrations"
        self.record("Migrations", self.cluster.migrate())
        self.phase = "canaux"
        self.guard.check()
        self.public, self.tls = certificate(self.root)
        if not self.local:
            self.serve(self.channels.provider, 11436)
        if self.coordination:
            self.phase = "coordination Redis"
            self.coordination.start()
        self.phase = "démarrage LiteLLM"
        self.start_proxy()
        admin = self.channels.admin
        if self.edge:
            from scripts.ubuntu_service import Admin

            admin = Admin(service=self.service, master=self.master, proof=self.proof)
        self.serve(admin, 4102, self.tls)
        if self.local or self.edge:
            from scripts.portal_runtime import AgentEntrance

            self.entrance = AgentEntrance(
                self.proof, guard=self.guard, blocked=tuple(self.channels.secrets)
            )
            relay = self.entrance
            if self.edge:
                from monitoring.portal_metrics import Instrumented, Metrics

                self.metrics = Metrics()
                relay = Instrumented(relay, self.metrics)
            self.serve(relay, 4103)
        else:
            self.serve(self.channels.agents, 4103)
        self.store.initialize("litellm")
        with self.store.transaction() as db:
            for login, password in self.passwords.items():
                self.guard.check()
                role = "admin" if login == "admin" else "student"
                models = {"admin": (), "alpha": MODELS, "beta": MODELS[:1]}[login]
                if self.local:
                    models = models[:1]
                self.users[login] = add_user(db, login, login, role, password, models)
        self.start_portal()
        if self.edge:
            self.edge.start()
        self.check_listeners()

    def check_listeners(self):
        observed = listeners(ollama=bool(self.engine), edge=bool(self.edge))
        expected = {55433, 4101, 4102, 4103, 8766}
        if not self.local:
            expected.add(11436)
        if self.edge:
            expected.add(443)
            master = psutil.Process(self.edge.process.pid)
            owners = {master.pid, *(child.pid for child in master.children())}
            if not any(port == 443 and pid in owners for _, port, pid in observed):
                raise Abort("écoute Nginx")
        if self.engine:
            expected.add(11434)
            if (
                self.engine.process.poll() is not None
                or ("127.0.0.1", 11434, self.engine.process.pid) not in observed
            ):
                raise Abort("processus Ollama")
        if self.coordination:
            expected.update({*self.channels.worker_ports, 46379})
            owners = {port: pid for _, port, pid in observed}
            if any(
                owners.get(port) != process.pid
                for port, process in self.workers.items()
            ):
                raise Abort("workers inattendus")
            if owners.get(46379) != self.coordination.server.pid:
                raise Abort("Redis inattendu")
        if {p for _, p, _ in observed} != expected or any(
            ip != "127.0.0.1" for ip, _, _ in observed
        ):
            raise Abort("interfaces de recette")
        self.record("Écoutes locales vérifiées", len(observed))

    def restart(self):
        self.phase = "redémarrage"
        self.portal.stop()
        self.stop_proxy()
        self.cluster.stop()
        self.guard.check()
        self.cluster.start()
        self.start_proxy()
        self.start_portal()
        self.check_listeners()

    def cleanup_keys(self):
        if (
            not hasattr(self, "gateway")
            or 4101 not in self.workers
            or self.workers[4101].poll() is not None
        ):
            return
        with self.store.transaction() as db:
            reserved = db.execute("SELECT 1 FROM keys LIMIT 1").fetchone()
        if not reserved:
            self.record("Aucune émission", 0)
            return
        from portal.litellm import identity

        for login in ("alpha", "beta"):
            if login not in self.users:
                continue
            owner = self.users[login]
            rows = self.gateway._list({"user_id": identity(owner)})
            for row in rows:
                alias = row.get("key_alias")
                with self.store.transaction() as db:
                    local = db.execute(
                        "SELECT 1 FROM keys WHERE alias=? AND owner=?", (alias, owner)
                    ).fetchone()
                if not local:
                    raise Abort("alias de recette non reconnu")
                self.gateway.revoke(owner, alias)
                self.record("Révocation de nettoyage", 200)
            if self.gateway._list({"user_id": identity(owner)}):
                raise Abort("clé résiduelle")
        self.record("Clés résiduelles", 0)

    def close(self):
        errors = []
        for step, action in [
            ("Nginx", self.edge.stop if self.edge else None),
            ("portail", self.portal.stop if self.portal else None),
            ("révocation", self.cleanup_keys if not self.guard.low.is_set() else None),
            ("clients", self.close_clients),
            *(("canal", service.stop) for service in reversed(self.services)),
            ("proxy", self.stop_proxy),
            (
                "Diagnostic Redis",
                self.coordination.diagnostics if self.coordination else None,
            ),
            ("Redis", self.coordination.stop if self.coordination else None),
            ("cluster", self.cluster.stop),
            ("Ollama", self.engine.stop if self.engine else None),
        ]:
            if action is None:
                continue
            try:
                action()
            except Exception as exc:  # noqa: BLE001 - garantir la clôture après une erreur externe
                errors.append(step)
                self.record("Échec arrêt " + step, type(exc).__name__)
        if self.guard.low.is_set():
            errors.append("RAM")
            self.record("Seuil mémoire franchi", 1)
        if self.channels.fixture:
            self.record(
                "Requêtes de génération reçues", len(self.channels.fixture.calls)
            )
            for path in sorted(set(self.channels.fixture.routes)):
                self.record(
                    "Fournisseur " + path, self.channels.fixture.routes.count(path)
                )
            for reason in self.channels.fixture.rejections:
                self.record("Refus fournisseur", reason)
        if self.local:
            if hasattr(self, "entrance"):
                self.record("Refus des agents", self.entrance.rejections)
            self.record(
                "Routes agents",
                self.entrance.events if hasattr(self, "entrance") else [],
            )
        else:
            self.record("Appels au fournisseur", self.channels.provider_requests)
        remaining = listeners(ollama=bool(self.engine), edge=bool(self.edge))
        self.record("Ports encore ouverts", len(remaining))
        self.record("Requêtes refusées du fournisseur", self.channels.provider_denied)
        if errors or remaining or self.channels.provider_denied:
            raise Abort("clôture incomplète")

    def close_clients(self):
        for client in self.clients:
            client.close()

    def check_secrets(self):
        values = [value.encode() for value in self.channels.secrets]
        paths = [self.cluster.log, self.store.path, self.config]
        if self.edge:
            paths.append(self.root / "nginx-error.log")
        for path in paths:
            if path.exists() and any(value in path.read_bytes() for value in values):
                raise Abort("secret persistant")
        self.record("Secrets dans les journaux et la base portail", 0)

    def report(self, status):
        result = {
            "mode": "recovery"
            if getattr(self, "recovery", False)
            else "edge"
            if self.edge
            else "e2e"
            if self.local
            else "quotas"
            if self.channels.fixture
            else "administration",
            "status": status,
            "phase": self.phase,
            "initial_mib": self.initial_mib,
            "minimum_mib": self.guard.minimum // 1024**2,
            "steps": self.steps,
            "events": self.channels.events,
            "workers": self.channels.dispatches,
            "key_checks": self.channels.key_checks,
            "generation_checks": self.channels.generation_checks,
        }
        content = json.dumps(result, indent=2, ensure_ascii=False)
        if any(value in content for value in self.channels.secrets):
            raise Abort("rapport non expurgé")
        target = ROOT / "artifacts" / (self.root.name + ".json")
        target.write_text(content, encoding="utf-8")
        if sys.platform == "linux":
            from .report import publish

            publish(result, self.channels.secrets)
        print("Rapport", target.name, flush=True)


def main():
    if Path(sys.prefix).resolve() != ROOT / ".venv312":
        raise Abort("environnement Python dédié requis")
    if sys.platform == "linux":
        if (
            os.getuid() == 0
            or os.getenv("GITHUB_ACTIONS") != "true"
            or os.getenv("RUNNER_OS") != "Linux"
        ):
            raise Abort("runner Linux dédié requis")
        os.umask(0o077)
        signal.signal(signal.SIGTERM, signal.default_int_handler)
    elif sys.platform != "win32":
        raise Abort("plateforme non prise en charge")
    if sys.argv[1:] not in (
        [],
        ["--quotas"],
        ["--quotas", "--redis"],
        ["--e2e"],
        ["--edge"],
        ["--recovery"],
    ):
        raise Abort("option non reconnue")
    edge = sys.argv[1:] == ["--edge"]
    recovery = sys.argv[1:] == ["--recovery"]
    if edge or recovery or (sys.platform == "linux" and "--quotas" in sys.argv):
        from .linux import check_isolation

        check_isolation()
    quotas = "--quotas" in sys.argv[1:] or edge
    local = sys.argv[1:] == ["--e2e"]
    if local:
        from .e2e import preflight

        diagnostic = preflight()
        if diagnostic["blockers"]:
            print("Prérequis", diagnostic["blockers"], flush=True)
            raise Abort("prérequis locaux incomplets")
    redis_mode = "--redis" in sys.argv[1:] or local or edge or recovery
    if redis_mode and not local and sys.platform != "linux":
        raise Abort("Redis réservé au runner Linux")
    if sys.platform == "linux" and not (quotas or local or recovery):
        raise Abort("qualification explicite requise")
    logging.disable(logging.CRITICAL)
    check_ports()
    guard = Guard()
    print("RAM initiale MiB", guard.check() // 1024**2, flush=True)
    try:
        with tempfile.TemporaryDirectory(
            prefix="portal-trial-", dir=ROOT / "artifacts"
        ) as folder:
            root = Path(folder)
            private_directory(root)
            trial = Trial(
                root, guard, quotas=quotas, redis_mode=redis_mode, local=local
            )
            status = "échec"
            try:
                if edge:
                    from .edge import Edge, exercise

                    trial.edge = Edge(trial)
                    trial.channels.worker_ports = (4101,)
                    trial.channels.fixture.allow_stream = True
                if recovery:
                    from .recovery import exercise

                    trial.recovery = True
                else:
                    trial.start()
                if local:
                    from .e2e import exercise
                elif not edge and not recovery:
                    if quotas:
                        from .quotas import exercise
                    else:
                        from .checks import exercise

                exercise(trial)
                status = "succès"
            except (Exception, KeyboardInterrupt) as exc:  # noqa: BLE001 - expurger les erreurs externes et garantir la clôture
                trial.record("Interruption " + trial.phase, type(exc).__name__)
                if isinstance(exc, Abort):
                    trial.record("Contrôle", str(exc))
            finally:
                try:
                    trial.close()
                    trial.check_secrets()
                except Exception as exc:  # noqa: BLE001 - expurger les erreurs externes et garantir la clôture
                    status = "échec"
                    trial.record("Clôture", type(exc).__name__)
                trial.report(status)
            return 0 if status == "succès" else 1
    finally:
        guard.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001 - expurger les erreurs externes et garantir la clôture
        print("Erreur de recette", type(exc).__name__)
        sys.exit(1)
