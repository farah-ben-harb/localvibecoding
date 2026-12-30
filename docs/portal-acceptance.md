# Protocole de recette réelle · En attente d’autorisation

La propriétaire doit approuver séparément l’environnement, les routes, les identités temporaires et la fenêtre de test. Chaque appel d’inférence nécessite un accord explicite. La recette se fait sur une instance isolée et un jeu de données fictif. Coordonner les ressources avec la session interactive. Réserver un point d’arrêt avant chaque étape.

## Préparation

- Relever le commit, les versions, les paramètres, les ports, la mémoire libre, les identités de test et la date. Vérifier la séparation des comptes, du stockage, des secrets et du réseau. Appliquer les seuils de la [méthode de charge](load-testing-methodology.md).
- Examiner les contrats LiteLLM 1.115.0, les règles de cache et les quotas par identité. Obtenir une autorisation spécifique pour toute modification du filtre. Les scripts du laboratoire et les profils permanents restent hors périmètre.
- Fixer les critères de validation et de retour arrière. Préparer une liste des alias de test avec leur propriétaire, leur expiration et l’identifiant d’opération. Ne pas enregistrer de secret ni de contenu de requête dans les preuves.

## Étapes sans inférence

1. Vérifier l’écoute locale, l’accès HTTPS lorsque prévu, l’expiration de session, les refus 401 et 403, l’origine, CSRF et les rôles.
2. Créer deux identités de test avec des droits différents. Vérifier les modèles vus par chacune via `GET /v1/models`. Comparer les retours avec les droits enregistrés. Vérifier les refus d’accès aux alias étrangers et aux interfaces de supervision.
3. Émettre une seule clé temporaire via `POST /key/generate`. Contrôler les restrictions, la durée de vie et le propriétaire. Tester les doubles soumissions et le retour d’une réponse incomplète. Vérifier le masquage et l’absence du secret dans les fichiers et les traces.
4. Révoquer par `POST /key/delete` avec `key_aliases`. Vérifier le refus de l’ancienne clé et l’absence de chevauchement. Simuler la perte de réponse dans un transport de test. Bloquer les nouvelles émissions jusqu’à confirmation de l’état final de l’opération et de la propriété de l’alias. Tester l’échec de création après révocation.
5. Contrôler les paramètres exportés des deux agents, les variables d’environnement et l’absence de fournisseur de secours. Vérifier le routage local et le refus des autres destinations sur le réseau de test.

## Étapes nécessitant une autorisation d’inférence

1. Tester chaque agent séparément sur le même alias autorisé et avec la même clé. Utiliser uniquement des entrées fictives courtes. Vérifier le modèle servi, la route, le statut et les compteurs. Comparer les agrégats du portail aux API supportées. Vérifier les refus de modèles interdits.
2. Sur un quota de test réduit, mesurer les limites RPM et TPM. Vérifier HTTP 429 à la limite puis après renouvellement, avec le même utilisateur et les deux clients. Vérifier le cumul des requêtes simultanées et la reprise à l’expiration de la fenêtre. Toute possibilité de contournement bloque l’ouverture du service.
3. Contrôler les métriques globales, la latence et le débit, les séries absentes et la séparation des données personnelles. Tester les agrégats par modèle et les erreurs. Comparer les mesures avec le même périmètre et la même fenêtre. Ne publier que les mesures réellement observées avec leurs paramètres.

## Clôture

Arrêter les essais dès qu’une anomalie, une pression mémoire ou un risque de conflit apparaît. Révoquer uniquement les alias de test dont la propriété est confirmée. Vérifier leur invalidation, effacer les variables temporaires et fermer les sessions de test. Documenter les anomalies, les contrôles non exécutés et les preuves expurgées. Soumettre le rapport à la propriétaire avant toute mise en service.
