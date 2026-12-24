# Roadmap

## Phase 1 — initialisation

- [x] Inventorier le matériel et les versions logicielles.
- [x] Créer le dépôt Git local sur `main`.
- [x] Créer la structure modulaire et les règles de sécurité.
- [x] Documenter l'architecture cible et les limites connues.
- [x] Validation de la phase 1.

## Phase 2 — benchmark des modèles locaux

- [x] Implémenter le framework de benchmark Ollama en Python standard library.
- [x] Définir quatre scénarios identiques et des critères de validation déterministes.
- [x] Mesurer les deux modèles disponibles avec préchauffage séquentiel et trois répétitions.
- [x] Produire CSV, rapport Markdown et métadonnées de l'exécution.
- [x] Ajouter les tests unitaires avec API Ollama simulée.
- [x] Validation de la phase 2 et sélection de Qwen3 1.7B.

## Phase 3 — passerelle LiteLLM native

- [x] Installer le proxy dans un environnement isolé et vérifier les dépendances.
- [x] Configurer les deux alias, le contrôle d’accès et les scripts PowerShell.
- [x] Vérifier les routes HTTP, le streaming et la latence du modèle principal.
- [x] Validation de la phase 3 et fusion de la PR #2.

## Phase 4 — PostgreSQL et IAM

- [x] Installer le cluster local, vérifier SCRAM et appliquer les migrations.
- [x] Créer et tester deux profils avec quotas, suivi, rotation et révocation.
- [x] Vérifier la persistance, les permissions et le catalogue de sauvegarde.
- [ ] Validation de la phase 4 avant fusion.

## Phase 5 — agents et outils

- Utiliser les identités distinctes définies en phase 4.
- Définir un agent de programmation avec permissions minimales.
- Ajouter un serveur MCP local et tester la validation des chemins.

## Phase 6 — benchmarks reproductibles

- Définir un jeu de tâches versionné et non sensible.
- Capturer latence, tokens, mémoire, erreurs et qualité.
- Comparer les modèles et les harness sans inventer ni extrapoler les scores.

## Phase 7 — durcissement et CI

- Ajouter les tests automatisés, scans de secrets et contrôles de configuration.
- Documenter sauvegarde, rétention, mises à jour et réponse à incident.
- [x] Dépôt GitHub privé créé après validation explicite.
