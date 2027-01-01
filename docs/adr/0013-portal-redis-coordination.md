# ADR 0013 — Coordination des quotas LiteLLM par Redis

Statut accepté pour la qualification isolée · [Issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23) · [PR #24](https://github.com/farah-ben-harb/localvibecoding/pull/24)

## Contexte

La [phase 11 bis](../portal-quota-ci.md) a montré que les quotas survivaient à la rotation d’une clé, puis étaient réinitialisés après redémarrage du proxy. Le portail associe chaque clé à une identité stable. La limite appliquée par une instance seule ne suffit pas lorsqu’une seconde instance prend le relais.

## Décision

Utiliser `general_settings.coordination_redis` de LiteLLM 1.115.0 pour partager les limites par identité et par clé. Activer `general_settings.fail_closed_rate_limit_enforcement` et vérifier la disponibilité du stockage avant admission. Conserver les agrégats PostgreSQL pour la consultation et les contrôles d’activité. Maintenir le cache des réponses désactivé.

Le [lanceur](../../scripts/portal_recipe/trial.py) démarre deux processus distincts sur les ports 4101 et 4104. L’entrée des agents alterne les requêtes. Les opérations administratives restent sur le canal privé. Les deux processus utilisent le même cluster PostgreSQL, la même configuration d’identité et une instance Redis dédiée. Un certificat signé par une autorité éphémère authentifie le serveur. Le compte Redis est distinct de la clé maître et des clés étudiantes. Le port sans TLS est fermé. Le journal AOF est synchronisé à chaque écriture et la politique d’éviction est `noeviction`.

La sonde TLS de chaque worker vérifie le marqueur de l’essai et l’identifiant du processus Redis avant chaque admission. Le marqueur d’activation de l’ancien processus ne suffit jamais à rouvrir l’accès après un redémarrage. Le lanceur publie le nouvel identifiant après vérification de la relecture de l’AOF. Une absence de réponse ou une incohérence produit HTTP 503. Le limiteur natif reste actif en complément de cette vérification.

## Options examinées

- Les compteurs du processus ont perdu leur état au redémarrage. Cette solution a échoué à la qualification.
- Les agrégats PostgreSQL arrivent après la requête. Une lecture suivie d’une admission pourrait accepter deux requêtes simultanées pour le même solde.
- La coordination Redis native permet de tester les décisions prises dans LiteLLM sans ajouter un second compteur applicatif. La disponibilité du stockage et le comportement de la version installée doivent être vérifiés avant ouverture.

## Limites

L’instance isolée du runner ne fournit aucune haute disponibilité. Le chiffrement du transport et les droits du répertoire protègent la recette. Le journal AOF contient des données de coordination sensibles. Un déploiement partagé exige un stockage durable protégé, un canal privé, des secrets gérés et des tests de panne sur la cible.

## Procédure de récupération

1. Bloquer les admissions sur tous les workers et conserver les preuves expurgées. Vérifier la disponibilité de Redis, le certificat, les droits du compte de coordination, la politique `noeviction` et le dernier état d’écriture AOF. Les refus pendant l’incident doivent rester en amont du fournisseur.
2. En cas de redémarrage de Redis, conserver le répertoire AOF d’origine, les fichiers de configuration et le certificat. Recharger le journal avec `aof-load-truncated no`. Contrôler le marqueur de l’instance puis vérifier les compteurs d’une identité de test. L’absence de marqueur, une troncature ou une erreur d’écriture impose de maintenir les admissions fermées.
3. Si l’état des compteurs est incertain, suspendre toute émission et attendre la fin des requêtes en cours. Ne réinitialiser ni Redis ni les clés pour contourner une limite. Reprendre uniquement après rétablissement du stockage et vérification de la fenêtre complète depuis la dernière admission possible. Les quotas de débit et les budgets de consommation doivent être rapprochés séparément.
4. Redémarrer les workers sur la même coordination. Vérifier la cohérence des refus 429 avant la fin de fenêtre, l’absence d’appel au fournisseur pour les refus, puis le retour à 200 à l’expiration normale. Les données de consommation doivent rester cohérentes entre LiteLLM et les tableaux de bord.
5. Pour clôturer une recette, révoquer les clés par le canal privé, vérifier leur absence et stopper les processus du seul essai. Supprimer le répertoire isolé et ses secrets. En cas de panne irréversible du runner, la destruction de l’instance éphémère supprime tous ses services et ses données.

Les services permanents nécessitent une procédure de déploiement et une autorisation propres. Les tests avec les agents réels restent soumis à validation.
