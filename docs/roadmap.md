# Roadmap

## Phase 1 — initialisation

- [x] Inventorier le matériel et les versions logicielles.
- [x] Créer le dépôt Git local sur `main`.
- [x] Créer la structure modulaire et les règles de sécurité.
- [x] Documenter l'architecture cible et les limites connues.
- [ ] Valider formellement cette phase avec la propriétaire du projet.

## Phase 2 — socle local minimal

- [x] Implémenter le framework de benchmark Ollama en Python standard library.
- [x] Définir quatre scénarios identiques et des critères de validation déterministes.
- [x] Mesurer les deux modèles disponibles avec préchauffage séquentiel et trois répétitions.
- [x] Produire CSV, rapport Markdown et métadonnées de l'exécution.
- [x] Ajouter les tests unitaires avec API Ollama simulée.
- [ ] Choisir l'emplacement de stockage des modèles et vérifier l'espace disponible.
- [ ] Définir les fichiers de configuration sans secrets.
- [ ] Proposer un Compose minimal pour LiteLLM, PostgreSQL, Prometheus et Grafana.
- [ ] Définir les contrôles de santé et les bindings locaux.

## Phase 3 — premiers modèles et agents

- Sélectionner un petit modèle de code compatible avec la VRAM/RAM.
- Définir un agent de programmation avec permissions minimales.
- Ajouter un serveur MCP local et tester la validation des chemins.

## Phase 4 — benchmarks reproductibles

- Définir un jeu de tâches versionné et non sensible.
- Capturer latence, tokens, mémoire, erreurs et qualité.
- Comparer les modèles et les harness sans inventer ni extrapoler les scores.

## Phase 5 — durcissement et CI

- Ajouter les tests automatisés, scans de secrets et contrôles de configuration.
- Documenter sauvegarde, rétention, mises à jour et réponse à incident.
- Préparer un dépôt GitHub privé uniquement après validation explicite.
