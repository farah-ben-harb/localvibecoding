import json
import os
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from unittest.mock import patch

from scripts import ubuntu, ubuntu_ops, ubuntu_units
from scripts.portal_runtime import vllm_profile


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        if os.name == "nt":
            original = Path.resolve

            def linux_path(path, *args, **kwargs):
                if path == ubuntu.DATA / "nginx":
                    return PurePosixPath("/var/lib/localvibe/nginx")
                return original(path, *args, **kwargs)

            resolve = patch.object(Path, "resolve", linux_path)
            resolve.start()
            self.addCleanup(resolve.stop)
        self.cfg = ubuntu.profile(ubuntu.ROOT / "deploy/ubuntu/profile.example.json")

    def test_profile_and_no_external_engine(self):
        path = self.root / "profile.json"
        for key, value in (
            ("model", "org/name"),
            ("alias", "other"),
            ("gpus", [0, 0]),
            ("memory_fraction", 1.0),
            ("quantization", "custom"),
            ("bind", "0.0.0.0"),
            ("management", "0.0.0.0/0"),
        ):
            path.write_text(json.dumps({**self.cfg, key: value}))
            with self.assertRaises(ValueError):
                ubuntu.profile(path)
        args = ubuntu.engine_args(self.cfg)
        self.assertIn("127.0.0.1", args)
        self.assertNotIn("--trust-remote-code", args)

    def test_units_are_idempotent_and_credentials_scoped(self):
        ubuntu_units.prepare(self.cfg, self.root)
        ubuntu_units.prepare(self.cfg, self.root)
        for service in (
            "agents",
            "portal",
            "monitor",
            "nginx",
            "pg",
            "redis",
            "engine",
        ):
            self.assertNotIn(
                "LoadCredential=master:",
                (self.root / f"lv-{service}.service").read_text(),
            )
        self.assertIn(
            "IPAddressDeny=any", (self.root / "lv-worker.service").read_text()
        )
        self.assertIn("ssl_verify", (self.root / "nginx.conf").read_text())
        with self.assertRaises(ValueError):
            ubuntu_units.prepare({**self.cfg, "context": 8192}, self.root)

    def test_vllm_route_and_lock(self):
        ubuntu_units.prepare(self.cfg, self.root)
        path = self.root / "litellm.yaml"
        with patch.dict(os.environ, {"PORTAL_ENGINE_TOKEN": "fixture"}):
            vllm_profile(path, self.cfg["alias"])
            path.write_text(
                path.read_text().replace("127.0.0.1:8000", "outside.invalid:8000")
            )
            with self.assertRaises(ValueError):
                vllm_profile(path, self.cfg["alias"])
        lock = ubuntu.linux_lock()
        self.assertNotIn("pywin32==", lock)
        self.assertIn("litellm==1.115.0", lock)

    def test_backup_rejects_modified_archive_or_existing_target(self):
        root = self.root / "backup"
        root.mkdir()
        (root / "postgres.dump").write_bytes(b"fixture")
        (root / "manifest.json").write_text(json.dumps(ubuntu_ops.checksums(root)))
        db = self.root / "dest.sqlite"
        aof = self.root / "aof"
        db.touch()
        with self.assertRaises(ValueError):
            ubuntu_ops.restore(root, db, aof, "fixture")
        db.unlink()
        (root / "postgres.dump").write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            ubuntu_ops.restore(root, db, aof, "fixture")
