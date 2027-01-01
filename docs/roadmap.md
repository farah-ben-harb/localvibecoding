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
- [x] Validation de la phase 4 et fusion de la PR #4.

## Phase 5 — agents et outils

- [x] Utiliser les identités distinctes de phase 4.
- [x] Tester les deux protocoles et les cinq scénarios par client.
- [x] Valider les limites constatées avant fusion.
- [ ] Stabiliser la lecture, les outils Anthropic et la consommation du 4B.
- [ ] Préparer les contrôles MCP lors d’une phase dédiée.

## Phase 5 bis — diagnostic des agents

- [x] Vérifier les deux routes et les actions sur fichiers avec le 1.7B.
- [x] Contrôler les corrections après échec des tests et révoquer les clés temporaires.
- [ ] Requalifier le format des réponses OpenCode et la stabilité sous pression mémoire.
- [x] Intégrer la PR #6 après validation dans `4ce0e4e`.

## Phase 6 — benchmarks reproductibles

- [x] Versionner huit tâches fictives et leurs critères de validation.
- [x] Comparer les clients sur le même modèle et publier les [mesures](phase6-validation.md).
- [x] Préparer le [protocole GPU](gpu-qualification-plan.md) pour les modèles disponibles sur la machine 5.
- [x] Valider la comparaison et intégrer la PR #8 dans `8015da7`.

## Phase 7 — MCP et intégration GitHub

- [x] Exposer sept outils en lecture seule sur stdio.
- [x] Vérifier les accès autorisés, les refus et les appels réels des deux agents.
- [x] Publier les [mesures](phase7-validation.md) et les [règles de sécurité](mcp-security.md).
- [x] Intégrer la PR #10 après validation dans `db91f58`.

## Phase 8 — observabilité

- [x] Installer Prometheus et Grafana OSS sur D: et vérifier les empreintes des archives.
- [x] Collecter les mesures de LiteLLM, du serveur MCP et du poste Windows.
- [x] Versionner trois tableaux de bord et six [règles locales](alerting-runbook.md).
- [x] Vérifier le redémarrage, la consommation et les [résultats de validation](phase8-validation.md).
- [x] Intégrer la PR #12 après validation dans `292625a`.

## Phase 9 — charge, résilience et durcissement

- [x] Développer le [client asynchrone](../benchmarks/load/README.md) et comparer les paliers à un et deux utilisateurs.
- [x] Vérifier les quotas, les refus et la révocation des clés de test.
- [x] Mesurer la reprise des services et restaurer une copie PostgreSQL isolée.
- [x] Publier les [mesures](phase9-validation.md) et préparer le [protocole GPU](gpu-qualification-plan.md).
- [ ] Reprendre le palier à quatre si les ressources le permettent.
- [x] Intégrer la PR #14 après validation dans `7a5ac6f`.

## Phase 10 — CI et exploitation

- [x] Verrouiller le profil Windows Python 3.12 et vérifier la CI hébergée.
- [x] Exécuter la [recette finale](final-validation.md) et compléter la [matrice de traçabilité](requirements-traceability.md).
- [x] Préparer le [transfert GPU](gpu-deployment-guide.md) et les [notes de version](release-notes-v1.0.0.md).
- [x] Obtenir la validation de la recette Windows et l’autorisation de publier la version 1.0.0 après les contrôles finaux.
- [ ] Qualifier le serveur GPU après autorisation.

## Phase 11 — Portail Self-Service AI

[Issue #21](https://github.com/farah-ben-harb/localvibecoding/issues/21) · [Guide](portal-guide.md) · [Validation](portal-validation.md)

- [x] 11.1 Architecture, diagrammes, modèle de menace et environnement autonome.
- [x] 11.2 Authentification de démonstration, rôles, sessions et contrat OIDC.
- [x] 11.3 Catalogue filtré et résultats historiques.
- [x] 11.4 Cycle de vie des clés, quotas par identité et reprise.
- [x] 11.5 Assistant Claude Code et OpenCode avec test simulé.
- [x] 11.6 Tableaux de bord, administration et audit.
- [x] 11.7 Tests sur données fictives et intégration des contrôles CI.
- [x] 11.8 Documentation de la démonstration et protocole de recette.
- [x] Qualifier les API de consommation, les quotas par identité et Claude Code CLI dans la recette Ubuntu. Conserver la réserve OpenCode.
- [ ] Après autorisation institutionnelle, configurer l’émetteur OIDC et le cluster PostgreSQL dédié à LiteLLM. Valider le stockage SQLite du portail en processus unique.

## Phase 11 bis — Client LiteLLM

- [x] Valider l’[ADR 0010](adr/0010-portal-litellm-integration.md) et le [protocole isolé](portal-integration-acceptance.md).
- [x] Implémenter les [contrats HTTP](portal-litellm-client.md) et tester la gestion des identités, des clés et de la consommation hors ligne.
- [x] Exécuter la [recette administrative isolée sans inférence](portal-admin-recipe-report.md).
- [x] Exécuter la [qualification des quotas sur Ubuntu](portal-quota-ci.md) et mesurer la perte des compteurs au redémarrage.

## Phase 11 ter — Coordination Redis

- [x] Configurer la [coordination Redis avec TLS et AOF](adr/0013-portal-redis-coordination.md) pour les deux workers de recette.
- [x] Vérifier la [persistance des quotas sur Ubuntu](portal-redis-validation.md) après arrêt brutal de Redis et redémarrage des workers.

## Phase 11 quater — Portail et agents locaux

- [x] Partager le [contrôle d’admission Redis](adr/0014-portal-local-runtime.md) entre le profil d’exploitation local et la qualification Ubuntu.
- [x] Vérifier les prérequis locaux et consigner le [diagnostic de suspension](portal-e2e-validation.md).
- [x] Exécuter les deux agents et Qwen3 1.7B sur le [runner Ubuntu isolé](portal-e2e-ubuntu.md). Vérifier le code, MCP, la consommation, les quotas, la rotation et la révocation.
- [ ] Confirmer la reproductibilité du contenu OpenCode avec le [protocole machine 5](portal-e2e-machine5.md).
- [x] Validation de la plateforme et de Claude Code CLI comme agent principal. OpenCode reste expérimental.

## Phase 12 — HTTPS et isolation réseau

[Issue #31](https://github.com/farah-ben-harb/localvibecoding/issues/31) · [PR #37](https://github.com/farah-ben-harb/localvibecoding/pull/37) · [Architecture et recette](portal-https.md)

- [x] Préparer deux origines HTTPS sur Nginx et un filtrage explicite.
- [ ] Valider les paramètres institutionnels et les règles de pare-feu avec le service informatique.

## Phase 13 — IAM

- [x] Tester le [flux OIDC et la révocation](portal-oidc.md) avec un fournisseur de test. [Issue #32](https://github.com/farah-ben-harb/localvibecoding/issues/32).
- [ ] Confirmer les paramètres d’identité institutionnels et les habilitations.

## Phase 14 — Supervision du portail

- [x] Tableau Grafana, collecte locale et règles Prometheus. [Supervision du portail](portal-observability.md) · [Issue #33](https://github.com/farah-ben-harb/localvibecoding/issues/33).

## Phase 15 — Déploiement Ubuntu

- [x] Profil hors ligne, unités systemd et restauration sur données fictives. [Déploiement Ubuntu](ubuntu-deployment.md) · [Issue #34](https://github.com/farah-ben-harb/localvibecoding/issues/34).

## Phase 16 — CI et DevSecOps

- [x] Recettes isolées HTTPS, quotas et restauration sur Ubuntu. [CI et DevSecOps](portal-devsecops.md) · [Issue #35](https://github.com/farah-ben-harb/localvibecoding/issues/35).

## Phase 17 — Préparation ESIGELEC

- [x] Dossier de déploiement, recette sur site et campagne à 30 étudiants. [Préparation ESIGELEC](esigelec-readiness.md) · [Issue #36](https://github.com/farah-ben-harb/localvibecoding/issues/36).

## Candidat v1.1.0-rc.1

- [x] Intégrer les sept PR dans l’ordre et vérifier les contrôles de chaque fusion. [Rapport](esigelec-final-report.md).
- [x] Préparer les [notes du candidat](release-notes-v1.1.0-rc.1.md) et le [dossier institutionnel](esigelec-readiness.md).
- [ ] Valider la version candidate avant publication.
- [ ] Confirmer l’inventaire et les autorisations, les certificats, le SSO et l’isolation.
- [ ] Qualifier le profil vLLM, la reprise et la [campagne à 30 étudiants](esigelec-load.md).

## Qualification des clients et transfert GPU

- [ ] Valider le réseau, le fournisseur d’identité, les GPU et la capacité sur la machine 5 selon le [cahier de recette](esigelec-acceptance.md).

[Issue #25](https://github.com/farah-ben-harb/localvibecoding/issues/25) · [Décision sur les clients](adr/0011-desktop-profiles.md)

- [x] Documenter les [essais Desktop](agents/claude-desktop.md), le chat local et le cycle MCP en lecture seule.
- [x] Conserver Claude Code CLI comme agent principal, OpenCode comme alternative expérimentale et Desktop pour le chat.
- [ ] Reprendre la qualification Code dans un espace fictif, en commençant par une lecture vérifiable.
- [x] Préparer le [lanceur Linux](../benchmarks/agents/README.md#linux--préparation-hors-ligne) et ses tests hors ligne. [Issue #27](https://github.com/farah-ben-harb/localvibecoding/issues/27).
- [ ] Qualifier les services et exécuter le [protocole machine 5](machine5-agent-benchmark.md) après réservation et autorisation.
