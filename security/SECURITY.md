# Politique de sécurité initiale

## Principes

1. **Aucun secret dans Git.** Les mots de passe, clés API, tokens, certificats privés et fichiers `.env` restent hors suivi Git. `.env.example` ne contient que des noms et des valeurs vides ou non sensibles.
2. **Exposition locale uniquement.** Les services de développement écoutent `127.0.0.1` par défaut. Toute exposition réseau, ouverture de port ou publication nécessite une confirmation explicite.
3. **Moindre privilège.** Les agents et serveurs MCP n'accèdent qu'aux chemins et outils nécessaires à leur tâche.
4. **Périmètre strict.** Les actions de l'agent sont limitées au dossier `localvibecoding-lab`, sauf autorisation explicite.
5. **Confirmation avant action sensible.** Demander confirmation avant suppression, écrasement, élévation de privilèges, installation, téléchargement volumineux, déploiement, accès distant ou push Git.
6. **Traçabilité.** Les actions importantes, configurations, versions de modèles et paramètres de benchmark doivent être documentés.

## Menaces initiales

- fuite de secrets par commit, logs ou prompts ;
- outil MCP trop permissif sur le système de fichiers ;
- service local exposé par erreur sur le réseau ;
- consommation excessive d'espace disque, de RAM ou de VRAM ;
- résultats de benchmark non reproductibles ou présentés sans leurs conditions ;
- dépendance ou image non vérifiée lors d'un futur déploiement.

## Contrôles prévus

- revue de `.gitignore` et scan de secrets avant les commits importants ;
- variables locales séparées de la configuration versionnée ;
- allowlists de chemins et d'outils pour les serveurs MCP ;
- healthchecks, ports explicitement documentés et bind local ;
- versions épinglées et provenance documentée pour les images et dépendances ;
- sauvegarde et rétention définies avant de stocker des traces ou prompts.

## Passerelle Windows

Le premier lancement génère 32 octets aléatoires avec `secrets.token_hex`. Windows DPAPI chiffre la clé dans `.gateway/master.secret` pour le compte courant. Git ignore ce dossier. Le serveur déchiffre la clé en mémoire et renseigne `LITELLM_MASTER_KEY` dans son propre processus. Le vérificateur utilise la même protection. Réserver la clé à l’administration et aux tests.

Le filtre autorise la santé, la liste des modèles et le chat textuel des deux alias. La création et la révocation de clés exigent la clé maître. Les requêtes de chat excluent les surcharges de fournisseur et les outils. Les scripts contrôlent les adresses d’écoute. Un processus local peut appeler Ollama directement ou accéder aux secrets du même compte Windows. Cette configuration suppose un poste de confiance.

La configuration désactive la télémétrie, la journalisation des messages et les journaux d’erreurs en base. Les compteurs de consommation restent actifs. Les sorties du serveur et les journaux d’accès Uvicorn sont désactivés. Le vérificateur affiche uniquement des statuts et des mesures. Les journaux propres à Ollama dépendent de son réglage local.

## PostgreSQL et identités

DPAPI protège les mots de passe, les clés virtuelles et le sel de LiteLLM. Les permissions NTFS limitent les fichiers sensibles au compte courant, à SYSTEM et aux administrateurs. Les secrets déchiffrés restent accessibles au processus qui les utilise. Les sauvegardes PostgreSQL sont sensibles et protégées par les ACL du dossier. Prévoir un stockage chiffré pour toute copie externe.

PostgreSQL écoute uniquement sur 127.0.0.1 avec SCRAM-SHA-256. Les journaux de requêtes et de paramètres sont désactivés. L’application utilise un compte propriétaire de sa base pour les migrations. Un compromis de ce compte permettrait de modifier les données et le schéma de cette base.

Le watchdog de processus Prisma est désactivé sur Windows en raison du comportement de `os.kill`. Le contrôle de démarrage reste actif. En cas de panne, vérifier la base puis redémarrer LiteLLM. Les quotas sont locaux au processus et la rotation par remplacement implique une courte coexistence des clés.
