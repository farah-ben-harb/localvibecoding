# localvibecoding

Plateforme locale et sécurisée pour expérimenter plusieurs agents IA de programmation avec des LLM open-weight, une passerelle API, des serveurs MCP, du monitoring et des benchmarks reproductibles.

## État du projet

Phase 9 — [tests de charge](benchmarks/load/README.md), [résultats mesurés](docs/phase9-validation.md), [résilience](docs/resilience-testing.md) et [contrôles IAM](docs/hardening-checklist.md). La campagne locale a comparé un et deux utilisateurs sur Qwen3 1.7B. Le palier à quatre a été suspendu par le contrôle mémoire.

Phase 8 — supervision locale de LiteLLM, du serveur MCP et du PC. Prometheus évalue six règles et Grafana affiche trois tableaux de bord. Consulter le [guide Windows](docs/monitoring-installation.md), les [métriques](docs/monitoring-metrics.md), les [alertes](docs/alerting-runbook.md) et le [rapport de validation](docs/phase8-validation.md).

Après installation et démarrage de PostgreSQL, Ollama et LiteLLM, utiliser PowerShell 7 depuis la racine du projet.

```powershell
.\scripts\Start-Monitoring.ps1
.\scripts\Test-Monitoring.ps1
.\scripts\Stop-Monitoring.ps1
```

Phase 7 — serveur MCP local en lecture seule pour OpenCode et Claude Code. Le [guide d’installation](docs/mcp-installation.md) décrit les essais, le [rapport](docs/phase7-validation.md) détaille les mesures et le [guide GitHub](docs/mcp-github-integration.md) décrit les accès et leur révocation.

Phase 6 — [banc d’essai](benchmarks/agents/README.md), [résultats](docs/phase6-validation.md), [méthode](docs/agents-benchmark-methodology.md) et [protocole GPU](docs/gpu-qualification-plan.md) à exécuter sur la machine 5.

Les commandes historiques ci-dessous utilisent les profils permanents. Le [guide de diagnostic](docs/agents/troubleshooting.md) conserve les essais de phase 5 bis.

Après démarrage des services, lancer un seul scénario à la fois. Les scripts chargent les clés virtuelles depuis DPAPI et utilisent un répertoire isolé par essai.

```powershell
.\scripts\Start-OpenCode.ps1 generation
.\scripts\Start-ClaudeCode.ps1 generation
```

Le rapport décrit les essais réussis et les limites. [Validation](docs/phase5-validation.md) · [OpenCode](docs/agents/opencode.md) · [Claude Code](docs/agents/claude-code.md) · [Outils](docs/agents/tool-calling.md)

Depuis la racine du projet, utiliser PowerShell 7 avec Ollama déjà actif sur `127.0.0.1:11434`. Pour recréer l’environnement dédié, utiliser Python 3.10 x64 et uv.

```powershell
uv venv --no-python-downloads --python "C:\Program Files\Python310\python.exe" .venv
uv pip install --python .venv\Scripts\python.exe --only-binary :all: -r config/requirements-litellm.txt
uv pip check --python .venv\Scripts\python.exe
```

Pour une première installation, suivre le [guide PostgreSQL](docs/postgresql-integration.md). Pour un cluster existant arrêté, démarrer PostgreSQL avant LiteLLM. Le contrôle simple teste la base, la santé et les alias. L’option `--full` vérifie aussi l’authentification, la conversation et le streaming. L’option `--measure` ajoute une comparaison de latence.

```powershell
.venv\Scripts\python.exe scripts/postgresql.py start
.\scripts\Start-LiteLLM.ps1
.\scripts\Test-LiteLLM.ps1 --full
.venv\Scripts\python.exe scripts/postgresql.py usage
.venv\Scripts\python.exe -m unittest discover -s tests -v
.\scripts\Stop-LiteLLM.ps1
.venv\Scripts\python.exe scripts/postgresql.py stop
```

Consulter le [rapport de phase 4](docs/phase4-validation.md), le [guide IAM](docs/iam-and-virtual-keys.md) et la [politique de sécurité](security/SECURITY.md) avant de connecter un client.

L’[inventaire initial](docs/hardware-inventory.md) décrit le poste avant les installations.

## Architecture cible

Les agents de programmation appellent une passerelle LiteLLM. LiteLLM route vers Ollama pour les modèles locaux compatibles avec les ressources disponibles, ou vers vLLM dans un scénario futur disposant de ressources GPU adaptées. Les services PostgreSQL, MCP, Prometheus et Grafana restent sur le réseau local de la plateforme.

```text
Agents IA / harness
        |
        v
     LiteLLM
      /   \
     v     v
  Ollama  vLLM (optionnel)
      \   /
       v
    LLM local

PostgreSQL <---- LiteLLM / agents / benchmarks
MCP servers <--- agents, accès local contrôlé
LiteLLM et MCP -> exporteur local <- Prometheus <- Grafana
```

Les détails sont dans [`docs/architecture.md`](docs/architecture.md).

## Arborescence

```text
infra/                  Infrastructure et futurs Docker Compose
config/                 Configurations modèles, gateway et agents
benchmarks/models/      Benchmarks des LLM
benchmarks/agents/      Benchmarks des harness
benchmarks/load/        Charge asynchrone, scénarios, mesures et graphiques
mcp_servers/            Serveur MCP en lecture seule
monitoring/             Exporteur, règles Prometheus et dashboards Grafana
security/               Hardening et politique de sécurité
scripts/                Automatisation
tests/                  Tests automatisés
docs/                   Architecture, inventaire et roadmap
.github/workflows/      Futures pipelines CI/CD
```

## Règles essentielles

- aucun secret, jeton ou mot de passe dans Git ;
- aucun service exposé publiquement par défaut ; les bindings locaux utilisent `127.0.0.1` ;
- toutes les modifications restent limitées à ce dossier projet ;
- confirmation explicite requise avant une action sensible, destructive, distante ou coûteuse ;
- aucun résultat de benchmark ne doit être inventé ; les conditions d’exécution doivent être enregistrées ;
- les modèles volumineux et les conteneurs ne sont pas téléchargés ou démarrés automatiquement.

Voir [`AGENTS.md`](AGENTS.md) et [`security/SECURITY.md`](security/SECURITY.md).

## Résultats des benchmarks

Le [banc des modèles](benchmarks/models/) mesure séparément le préchauffage, le TTFT, la latence, les compteurs de tokens, les débits natifs Ollama, la mémoire et la VRAM disponibles, sans exécuter le code généré.

Les résultats de la campagne validée sont dans `benchmarks/models/results/benchmark_results.csv`, `benchmarks/models/results/benchmark_report.md` et `benchmarks/models/results/benchmark_metadata.json`.

La [feuille de route](docs/roadmap.md) suit les validations par phase.
