# LocalVibeCoding AI v1.0.0

**Le laboratoire Windows 11 est validé.** Le déploiement GPU sous Ubuntu et la qualification à 30 utilisateurs restent à réaliser.

## Fonctionnalités

- Pile Windows autonome avec LiteLLM, Ollama, Qwen3 1.7B et 4B, PostgreSQL, Prisma et clés virtuelles sous DPAPI.
- Clients OpenCode et Claude Code avec profils isolés, permissions par tâche et serveur MCP local. Sept outils en lecture seule, dont cinq pour les métadonnées GitHub.
- Supervision des services, de la machine, des requêtes et des outils. Trois tableaux de bord et six règles d’alerte.
- Bancs reproductibles pour les modèles, les agents et la charge. Exports CSV et JSON, graphiques et procédures de reprise.
- Contrôles GitHub Actions sur runners hébergés, rapports JUnit et audits. Démarrage léger ou complet, arrêt contrôlé et recette locale.
- Profil Python 3.12.10 avec dépendances verrouillées. Les métadonnées des benchmarks utilisent des chemins relatifs au projet et masquent les chemins externes.

## Résultats

La [recette finale](final-validation.md) confirme les 64 tests Python initiaux et l’invocation réelle d’un outil par chaque agent. Un test de non-régression supplémentaire vérifie la confidentialité des chemins. Le [banc de charge](phase9-validation.md) a obtenu 15 réponses conformes, avec 10,68 tokens/s à un utilisateur et 11,75 tokens/s au total à deux. La restauration isolée a retrouvé les comptages des 131 tables.

## Limites

Le poste dispose de 2 Gio de VRAM. Le palier à quatre a été suspendu. Les résultats des agents dépendent de la tâche et du modèle. Les contrôles GitHub réels portent sur un dépôt public. L’isolement Windows ne remplace pas un cloisonnement entre comptes. Le [déploiement GPU](gpu-deployment-guide.md) reste à qualifier.

## Installation et exploitation

Le [guide d’installation](installation-guide.md) décrit les prérequis locaux. Les secrets, modèles, bases et environnements Python sont gérés séparément. Le [guide d’utilisation](user-guide.md) détaille les modes de démarrage, les vérifications et l’arrêt. L’[historique des changements](../CHANGELOG.md) relie les dix phases à leurs preuves.
