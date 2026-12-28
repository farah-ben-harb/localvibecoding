# ADR 0008 — Profil Python 3.12 et CI hébergée

Statut proposé pour l’[issue #15](https://github.com/farah-ben-harb/localvibecoding/issues/15). La [recette](../final-validation.md) documente la compatibilité observée.

## Contexte

Les versions corrigées de deux dépendances exigent Python 3.11 ou plus. Conserver Python 3.10 comme profil actif laisserait les avis ouverts. Une mise à jour globale du poste modifierait les autres projets. Un runner local exposerait la machine et ses identités aux workflows.

## Décision

Utiliser l’interpréteur Python 3.12.10 déjà disponible dans un environnement distinct du projet. Verrouiller les dépendances Windows et les outils de CI avec leurs empreintes. Générer Prisma sans migrer une seconde fois le cluster existant. Garder les essais réels sur le poste et les tests automatisés sur des runners GitHub hébergés.

## Conséquences

Les scripts utilisent `.venv312`. L’environnement historique reste séparé. Les tests portables vérifient les fonctions indépendantes de Windows. La CI valide les contrats avec des fixtures et la recette locale confirme les intégrations. Une nouvelle plateforme requiert son propre verrou et des adaptations pour les mécanismes Windows.
