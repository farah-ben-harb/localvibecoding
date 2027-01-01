# ADR 0020 — Validation institutionnelle par périmètre

Conserver le laboratoire et les preuves CPU. Retenir Claude Code CLI comme
agent principal qualifié. Maintenir OpenCode expérimental jusqu'à réussite
des contrôles de contenu reproductibles.

Adopter une [recette par étapes](../esigelec-acceptance.md) avec décision
distincte pour la sécurité, l'identité, les agents et la capacité. Les
résultats du fournisseur déterministe qualifient les contrats. Le modèle,
les performances GPU et l'identité institutionnelle nécessitent une validation
sur le serveur autorisé. Les seuils de la [campagne](../esigelec-load.md)
seront approuvés avant l'essai.

Cette décision garde un historique vérifiable et permet d'arrêter la campagne
à un palier inférieur. Si les critères échouent, maintenir l'entrée fermée,
documenter l'arrêt et appliquer la [procédure de retour arrière](../ubuntu-deployment.md).

## État du candidat v1.1.0-rc.1

Cahier de recette prêt pour revue. Les seuils et mesures de capacité restent à établir. [PR #42](https://github.com/farah-ben-harb/localvibecoding/pull/42) · [Preuves et limites](../esigelec-acceptance.md) · [Rapport de synthèse](../esigelec-final-report.md).
