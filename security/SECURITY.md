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

Cette politique est un socle de phase 1 ; elle devra être complétée avant tout déploiement.
