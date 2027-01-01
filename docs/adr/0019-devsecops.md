# ADR 0019 — Qualification continue et séparation des recettes

Exécuter les tests de sécurité et les contrôles de contrat à chaque
changement. Maintenir les trois recettes Ubuntu indépendantes pour
isoler les défaillances, borner la consommation et publier un rapport
expurgé par périmètre. Les tests privilégiés sont limités aux branches
approuvées et aux runners éphémères. Les actions de préparation se
terminent avant la fermeture du réseau.

Le [protocole](../portal-devsecops.md) conserve les essais réels et
leurs résultats négatifs dans une qualification distincte. Un échec de
recette bloque la validation du périmètre concerné. Le retour arrière
consiste à revenir à la dernière version validée de la recette et à
rejouer les contrôles avant toute fusion.

## État du candidat v1.1.0-rc.1

Trois workflows de qualification isolée et CI générale vérifiés. [PR #41](https://github.com/farah-ben-harb/localvibecoding/pull/41) · [Preuves et limites](../portal-devsecops.md) · [Rapport de synthèse](../esigelec-final-report.md).
