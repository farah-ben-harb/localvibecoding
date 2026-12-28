# ADR 0004 — Comparaison sur des tâches isolées

Décision proposée dans l’[issue #7](https://github.com/farah-ben-harb/localvibecoding/issues/7). Les preuves figurent dans le [rapport de phase 6](../phase6-validation.md).

## Contexte et options

Les profils permanents ont des quotas et des modèles différents. Une comparaison directe confondrait ces facteurs avec les comportements des agents. Une exécution de code libre donnerait davantage de latitude, avec un risque pour le poste et des résultats plus difficiles à reproduire.

## Décision

Utiliser le même alias local, une clé temporaire par essai et un serveur MCP limité aux fichiers fictifs. Conserver les routes et les instructions propres aux clients. Alterner l’ordre par paire et séparer le pilote de la campagne à chaud. Vérifier les traces et les résultats des opérations par un évaluateur indépendant.

## Conséquences

Le banc mesure la réussite de tâches contrôlées et le coût complet de chaque client. Les différences de format, de gabarit et de sélection d’outil restent visibles. Les résultats s’appliquent au jeu de tâches et aux conditions documentées. Le [protocole GPU](../gpu-qualification-plan.md) prévoit une qualification complémentaire pour chaque modèle disponible.
