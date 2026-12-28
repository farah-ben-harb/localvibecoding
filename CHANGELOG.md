# Historique des changements

## v1.0.0 — Laboratoire Windows validé

- Tests GitHub Actions sous Windows et Ubuntu, rapports JUnit, contrôle des configurations et vérification des dépendances.
- Profil Windows Python 3.12.10 verrouillé. Mise à niveau de `dnspython` vers 2.9.2 et de `filelock` vers 4.3.0. Génération Prisma séparée des migrations.
- Scripts de démarrage, d’arrêt et de recette. Mode léger et contrôle des instances actives.
- Validation des agents, des outils MCP, de GitHub, des quotas et de la supervision. Guides d’exploitation, matrice de traçabilité et protocole GPU.
- Chemins relatifs au projet dans les métadonnées des benchmarks et masquage des chemins externes.

Le déploiement GPU sous Ubuntu et la qualification à 30 utilisateurs restent à réaliser. Voir les [notes de version](docs/release-notes-v1.0.0.md).

## Étapes intégrées

| Phase | Évolution | Preuve |
|---|---|---|
| 1 | Inventaire, structure et règles de contribution | [Inventaire](docs/hardware-inventory.md) |
| 2 | Comparaison des deux modèles locaux | [Banc des modèles](benchmarks/models/results/benchmark_report.md) |
| 3 | Passerelle LiteLLM et protection DPAPI | [PR #2](https://github.com/farah-ben-harb/localvibecoding/pull/2) |
| 4 | PostgreSQL, quotas et clés virtuelles | [Phase 4](docs/phase4-validation.md) |
| 5 et 5 bis | Profils agents, diagnostic et outils contrôlés | [PR #6](https://github.com/farah-ben-harb/localvibecoding/pull/6) |
| 6 | Huit tâches comparables et mesures par agent | [PR #8](https://github.com/farah-ben-harb/localvibecoding/pull/8) |
| 7 | Serveur MCP stdio et lectures GitHub | [PR #10](https://github.com/farah-ben-harb/localvibecoding/pull/10) |
| 8 | Exporteur, Prometheus, Grafana et alertes | [PR #12](https://github.com/farah-ben-harb/localvibecoding/pull/12) |
| 9 | Charge progressive, résilience et restauration isolée | [PR #14](https://github.com/farah-ben-harb/localvibecoding/pull/14) |
| 10 | CI hébergée, recette Windows et préparation de la livraison | [PR #16](https://github.com/farah-ben-harb/localvibecoding/pull/16) · [Recette](docs/final-validation.md) |
