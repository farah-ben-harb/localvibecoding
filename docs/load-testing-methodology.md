# Méthode de test de charge

Le [client asynchrone](../benchmarks/load/load_runner.py) utilise Chat Completions en streaming sur la boucle locale. Le [scénario](../benchmarks/load/scenarios.json) fixe une consigne synthétique et une référence exacte. Le client compare la réponse après normalisation des espaces, puis la jette. Le rapport contient uniquement les mesures et le verdict.

## Configuration et déroulement

- Qwen3 1.7B via LiteLLM sur `127.0.0.1:4000`, température 0, raisonnement désactivé, contexte 4 096 et sortie plafonnée à 48 tokens.
- Une clé temporaire par utilisateur, limitée à l’alias principal, 20 RPM, 8 192 TPM et une requête simultanée. Une clé est réutilisée pour le préchauffage et les paliers successifs. Le maximum local de dix appels par utilisateur et par palier borne la charge.
- Une requête de préchauffage exclue des comparaisons. Chaque utilisateur enchaîne ses requêtes après la fin de la précédente. Les tâches démarrent ensemble. Les paliers de la campagne publiée utilisent cinq appels par utilisateur, 45 s d’admission et 30 s de délai total par requête.
- Les sondes vérifient LiteLLM, l’absence d’autre modèle, Grafana et les deux cibles Prometheus. La campagne utilise un verrou Windows partagé avec les tests d’agents. Les essais IAM et de panne se déroulent séparément.
- Les données sont exportées après chaque palier. Une erreur HTTP, un flux incomplet, une réponse incorrecte ou une interruption empêche le palier suivant. Aucun réessai automatique.

## Mesures

Le chronomètre monotone commence avant la requête HTTP. La latence totale va jusqu’à la fin du flux. Le TTFT est le délai avant le premier fragment de texte visible, hors métadonnées. L’intervalle entre le premier et le dernier fragment est mesurable si plusieurs fragments arrivent. Il inclut la transmission. Le TTFT inclut l’attente, le prétraitement, le chargement éventuel et le début de la génération. Ollama via LiteLLM ne fournit pas de chronomètre de file par requête. Le temps de calcul pur et la durée d’attente exacte restent inconnus.

Les appels réussis ont un HTTP 200, un fragment visible et le marqueur `[DONE]`. Le verdict de conformité est séparé du succès technique. Les données `usage` donnent les tokens d’entrée et de sortie. Si une valeur manque pour un succès, l’agrégat correspondant reste vide. Les fragments ne servent jamais à estimer le nombre de tokens.

| Mesure | Calcul |
|---|---|
| Taux de réussite | Flux complets divisés par les tentatives |
| Requêtes/s | Succès divisés par la durée réelle du palier |
| Tokens/s globaux | Tokens de sortie des succès divisés par la durée réelle du palier |
| Tokens/s individuels | Tokens de sortie de chaque utilisateur divisés par la même durée |
| Médiane et P95 | Succès ayant une mesure disponible. P95 au rang supérieur de 0,95 × n dans la série triée. |

Le palier commence au lancement des tâches et se termine à la dernière réponse. Avec moins de 20 mesures, le P95 correspond ici au maximum observé. La répétition du même prompt peut favoriser la réutilisation de calculs et les essais courts ne décrivent pas une charge prolongée.

## Garde-fous

La mémoire et le CPU du poste sont échantillonnés toutes les 250 ms. La VRAM du premier GPU est relevée environ chaque seconde via `nvidia-smi`, en Mio. La supervision reste active en parallèle à 30 s. Les pics concernent le poste entier, avec ses autres applications.

- Démarrer chaque palier avec au moins 3 072 Mio disponibles. Interrompre les tâches sous 2 048 Mio, avant le seuil critique de 1 536 Mio. Le fichier `.gateway/stop-load` permet aussi un arrêt.
- Pour quatre utilisateurs, exiger un palier à deux réussi, un minimum de 3 072 Mio disponibles pendant ce palier, au moins 4 096 Mio au moment de la décision et un pic de VRAM mesuré sous 1 740 Mio. Cette marge tient compte des 2 Gio de la MX350.
- Distinguer les refus 401/403, les 429 de limitation, les erreurs serveur, les délais et les échecs de transport. Les 429 volontaires du [contrôle IAM](hardening-checklist.md) sont hors campagne. Un 429 seul ne permet pas de diagnostiquer une saturation matérielle.

Voir le [guide du banc](../benchmarks/load/README.md) et les [résultats](phase9-validation.md).
