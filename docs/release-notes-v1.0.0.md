# LocalVibeCoding AI v1.0.0 — Notes préparatoires

Version en attente de validation. Le tag et la publication nécessitent un accord explicite.

## Fonctionnalités

- Pile Windows autonome avec LiteLLM, Ollama, Qwen3 1.7B et 4B, PostgreSQL, Prisma et clés virtuelles sous DPAPI.
- Clients OpenCode et Claude Code avec profils isolés, permissions par tâche et serveur MCP local. Sept outils en lecture seule, dont cinq pour les métadonnées GitHub.
- Supervision des services, de la machine, des requêtes et des outils. Trois tableaux de bord et six règles d’alerte.
- Bancs reproductibles pour les modèles, les agents et la charge. Exports CSV et JSON, graphiques et procédures de reprise.
- Contrôles GitHub Actions sur runners hébergés, rapports JUnit et audits. Démarrage léger ou complet, arrêt contrôlé et recette locale.

## Résultats

La [recette finale](final-validation.md) confirme les 64 tests Python et l’invocation réelle d’un outil par chaque agent. Le [banc de charge](phase9-validation.md) a obtenu 15 réponses conformes, avec 10,68 tokens/s à un utilisateur et 11,75 tokens/s au total à deux. La restauration isolée a retrouvé les comptages des 131 tables.

## Limites

Le poste dispose de 2 Gio de VRAM. Le palier à quatre a été suspendu. Les résultats des agents dépendent de la tâche et du modèle. Les contrôles GitHub réels portent sur un dépôt public. L’isolement Windows ne remplace pas un cloisonnement entre comptes. Le [déploiement GPU](gpu-deployment-guide.md) reste à qualifier.

## Préparation de la publication

Après validation de la PR, vérifier la révision fusionnée, la CI, les empreintes des dépendances et la présence des notes. Le workflow `Lab CI` propose une archive de revue sur demande avec `prepare_archive`. Contrôler la somme SHA-256 et les fichiers inclus. Le [guide d’installation](installation-guide.md) décrit les prérequis locaux. Les secrets, modèles, bases et environnements Python sont gérés séparément.

Attendre l’accord final avant de créer le tag `v1.0.0` ou de publier la release.
