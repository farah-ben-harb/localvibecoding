# Règles pour les agents

## Périmètre

- Le périmètre de travail est exclusivement le dossier racine de `localvibecoding-lab`.
- Préserver les fichiers existants et inspecter l'état Git avant toute modification.
- Ne pas modifier un dépôt Git parent, le profil utilisateur ou la configuration système sans demande explicite.

## Sécurité

- Ne jamais écrire de secret, jeton, mot de passe ou donnée personnelle dans un fichier suivi par Git.
- Ne jamais exposer un service sur `0.0.0.0` ou sur une interface publique sans validation explicite.
- Utiliser des placeholders dans les exemples et conserver les secrets dans `.env` non suivi ou dans un gestionnaire de secrets.
- Demander confirmation avant toute action destructive, distante, privilégiée, payante, ou susceptible de télécharger plusieurs gigaoctets.

## LLM et benchmarks

- Ne pas télécharger de modèle volumineux et ne pas lancer de conteneur sans demande explicite.
- Ne jamais inventer un score ou une mesure ; documenter le modèle, le commit, le matériel, les paramètres et la date.
- Conserver les benchmarks reproductibles, versionnés et séparés des artefacts générés.

## Qualité

- Préférer des changements petits, lisibles et vérifiables.
- Vérifier les fichiers suivis et l'état Git avant chaque commit.
- Ajouter ou mettre à jour la documentation et les tests concernés.
