# LocalVibeCoding AI

Laboratoire Windows pour comparer des agents de programmation sur des modèles locaux. OpenCode et Claude Code utilisent LiteLLM avec des clés virtuelles distinctes. Ollama exécute Qwen3 à la demande. PostgreSQL conserve les identités et les compteurs. Le serveur MCP expose sept outils en lecture seule. Prometheus et Grafana suivent les services et le matériel.

**Version 1.0.0 — Laboratoire Windows validé.** La [recette finale](docs/final-validation.md) couvre Windows 11. Le [guide GPU](docs/gpu-deployment-guide.md) décrit le déploiement Ubuntu et la qualification à 30 utilisateurs qui restent à réaliser.

## Démarrage

Suivre le [guide d’installation](docs/installation-guide.md) pour préparer Python 3.12.10, les modèles, la base et la supervision. Dans PowerShell 7.4 ou plus récent, depuis la racine du projet, lancer les commandes dans cet ordre. Le démarrage et le contrôle de base ne chargent aucun modèle.

```powershell
.\scripts\Start-Stack.ps1
.\scripts\Test-Stack.ps1
.\scripts\Stop-Stack.ps1
```

Ajouter `-Light` au démarrage pour omettre la supervision. Le [guide d’utilisation](docs/user-guide.md) présente les tests d’inférence, d’agents, de quotas et de lecture GitHub. Les essais réels demandent un lancement explicite.

## Résultats

| Campagne | Résultat observé |
|---|---|
| [Modèles](benchmarks/models/results/benchmark_report.md) | Qwen3 1.7B atteint 15,75 tokens/s en médiane sur Ollama. Le 4B atteint 5,44 tokens/s. |
| [Agents](docs/phase6-validation.md) | Sur 24 tâches chacun, OpenCode réussit 13 essais et Claude Code 14. |
| [Charge](docs/phase9-validation.md) | À chaud, 10,68 tokens/s pour un utilisateur et 11,75 tokens/s au total pour deux. |
| [Recette](docs/final-validation.md) | Les deux agents ont exécuté un appel MCP et restitué la révision attendue. Les trois tableaux de bord ont été vérifiés. |

Les essais de charge utilisent une tâche répétée et incluent l’attente dans la durée. Les chiffres du banc de modèles mesurent la génération du moteur. [Graphiques](benchmarks/load/results/comparison.png) · [CSV](benchmarks/load/results/results.csv) · [JSON](benchmarks/load/results/results.json)

## Documentation

- [Architecture et ports](docs/architecture.md) · [Présentation du projet](docs/project-summary.md) · [Matrice de traçabilité](docs/requirements-traceability.md)
- [Installation](docs/installation-guide.md) · [Utilisation](docs/user-guide.md) · [Exploitation](docs/operations-runbook.md)
- [IAM](docs/iam-and-virtual-keys.md) · [MCP](docs/mcp-architecture.md) · [Sécurité](security/SECURITY.md) · [Contrôles](docs/hardening-checklist.md)
- [Supervision](docs/observability-architecture.md) · [Métriques](docs/monitoring-metrics.md) · [Alertes](docs/alerting-runbook.md) · [Résilience](docs/resilience-testing.md)
- [Méthode de charge](docs/load-testing-methodology.md) · [Qualification GPU](docs/gpu-qualification-plan.md) · [Feuille de route](docs/roadmap.md)
- [Historique](CHANGELOG.md) · [Notes de version](docs/release-notes-v1.0.0.md) · [Règles de contribution](AGENTS.md)

## Vérification

```powershell
uv pip check --python .venv312\Scripts\python.exe
.venv312\Scripts\python.exe -m unittest discover -s tests
```

Le [workflow Lab CI](.github/workflows/ci.yml) exécute les tests portables sur Ubuntu et la suite Windows sur des runners GitHub hébergés. Il vérifie les configurations, les règles Prometheus, la syntaxe PowerShell, les secrets et les dépendances. Les rapports restent disponibles sept jours. La préparation d’une archive de revue est facultative et ne publie aucune release.

## Répertoires

- `scripts/` · Démarrage, arrêt, contrôle et exercices locaux.
- `config/` · Versions verrouillées, passerelle et profils agents.
- `benchmarks/` · Scénarios, mesures historiques et graphiques.
- `mcp_servers/` · Outils locaux et lectures GitHub autorisées.
- `monitoring/` · Exporteur, règles, provisioning et tableaux de bord.
- `tests/` · Tests automatisés et données fictives.
- `docs/`, `security/` et `.github/` · Documentation, politique de sécurité et CI.

Les secrets DPAPI, journaux de session, caches et environnements Python restent hors Git. Les services écoutent uniquement sur la boucle locale.
