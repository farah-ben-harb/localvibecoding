# ADR 0005 — Transport stdio pour le serveur MCP

Décision proposée dans l’[issue #9](https://github.com/farah-ben-harb/localvibecoding/issues/9). Les résultats figurent dans le [rapport de phase 7](../phase7-validation.md).

## Contexte et options

Le poste Windows exécute un agent à la fois. Un serveur HTTP local permettrait de partager une instance entre plusieurs clients, avec un port supplémentaire, des sessions à protéger et une gestion de l’authentification. Un processus stdio par client permet de limiter les outils à chaque tâche.

## Décision

Utiliser le SDK officiel Python en stdio. Le client démarre le serveur et le ferme avec sa session. Seule la sortie standard transporte les messages MCP. Les événements techniques sont journalisés séparément. OpenCode utilise ACP pour attendre la découverte avant le premier prompt. [Spécification des transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)

## Conséquences

Le serveur MCP ne requiert aucun port supplémentaire. Les outils et compteurs sont propres à chaque processus. Le démarrage du SDK ajoute un délai et la mémoire du processus s’ajoute à celle des agents. Les quotas locaux sont réinitialisés à chaque lancement. L’isolation reste celle du compte Windows. Le [guide de sécurité](../mcp-security.md) détaille les limites.
