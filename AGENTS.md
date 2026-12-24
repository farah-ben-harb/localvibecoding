# Règles pour les agents

## Périmètre

- Le périmètre de travail est exclusivement le dossier racine de `localvibecoding-lab`.
- Préserver les fichiers existants et inspecter l'état Git avant toute modification.
- Ne pas modifier un dépôt Git parent, le profil utilisateur ou la configuration système sans demande explicite.

## Workflow Git et GitHub

- Avant toute modification, vérifier `git status -sb`, l’historique et les remotes. Avec l’autorisation d’accès distant, exécuter `git fetch origin` et comparer `main` à `origin/main`. Préserver le travail local et signaler toute divergence.
- Associer chaque changement à une issue avec des critères d’acceptation. Créer une branche dédiée depuis la base validée, par exemple `feat/<sujet>`, `fix/<sujet>` ou `docs/<sujet>`. Réserver `main` aux intégrations validées.
- Sélectionner explicitement les fichiers à indexer. Relire le diff indexé et exécuter les contrôles avant chaque commit. Préférer des commits ciblés avec un message descriptif.
- Pousser uniquement la branche de travail autorisée. Ouvrir une PR vers `main` et relier l’issue avec `Closes #<numéro>`. Décrire les changements, les tests, les mesures, les risques et les limites.
- Attendre la validation explicite de la propriétaire avant la fusion. Privilégier un merge commit qui conserve les commits d’origine. Interdire le push direct sur `main`, le force push et la réécriture de l’historique publié.
- Après fusion confirmée, vérifier que les commits locaux sont inclus dans `origin/main`, puis synchroniser `main` avec `git merge --ff-only origin/main` après un fetch. En cas de divergence, interrompre la synchronisation et présenter les écarts.

## Sécurité

- Ne jamais écrire de secret, jeton, mot de passe ou donnée personnelle dans un fichier suivi par Git.
- Ne jamais exposer un service sur `0.0.0.0` ou sur une interface publique sans validation explicite.
- Utiliser des placeholders dans les exemples et conserver les secrets dans `.env` non suivi ou dans un gestionnaire de secrets.
- Demander confirmation avant toute action destructive, distante, privilégiée, payante, ou susceptible de télécharger plusieurs gigaoctets.

## DevSecOps

- Isoler les dépendances dans un environnement dédié, épingler les versions directes et vérifier leur cohérence. Documenter les sources et les changements de version.
- Appliquer le moindre privilège. Vérifier les interfaces d’écoute, les permissions et les refus d’accès. Réserver la clé maître à l’administration et aux tests. Séparer les identités des agents.
- Avant publication, contrôler les fichiers suivis, le diff et les commits à transmettre. Rechercher les secrets, les données personnelles et les informations internes, y compris dans les logs, les réponses de modèles et les artefacts. Masquer les valeurs sensibles dans les sorties.
- Exécuter les tests pertinents et `git diff --cached --check`. Signaler les échecs et les contrôles indisponibles. Suspendre la publication en cas de fuite ou de risque critique.

## LLM et benchmarks

- Ne pas télécharger de modèle volumineux et ne pas lancer de conteneur sans demande explicite.
- Ne jamais inventer un score ou une mesure ; documenter le modèle, le commit, le matériel, les paramètres et la date.
- Conserver les benchmarks reproductibles, versionnés et séparés des artefacts générés.

## Qualité

- Préférer des changements petits, lisibles et vérifiables.
- Vérifier les fichiers suivis et l'état Git avant chaque commit.
- Ajouter ou mettre à jour la documentation et les tests concernés.

## Documentation

- Mettre à jour le README, l’architecture, la feuille de route et la politique de sécurité selon les changements. Indiquer les commandes de reproduction et distinguer l’état déployé de la cible.
- Consigner les décisions structurantes dans `docs/adr/` avec un numéro stable, le contexte, les options, la décision, les conséquences et le statut. Relier chaque ADR à l’issue et aux preuves de validation.
- Conserver les mesures datées et leurs paramètres. Documenter les limites et les données manquantes. Préserver les résultats historiques.
