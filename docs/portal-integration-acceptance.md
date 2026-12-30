# Phase 11 bis — Recette isolée et retour arrière

Protocole validé pour [l’issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23). Les étapes ci-dessous décrivent une cible. Les [contrats hors ligne](portal-integration-validation.md) sont validés avec des réponses simulées. Les contrats et restrictions sont détaillés dans [l’ADR 0010](adr/0010-portal-litellm-integration.md).

Le [rapport de recette administrative](portal-admin-recipe-report.md) consigne les résultats du 30 décembre 2026 et les adaptations du lanceur local. Le [rapport de qualification Ubuntu](portal-quota-ci.md) consigne les mesures réalisées après les [interruptions Windows](portal-quota-validation.md).

## Configuration de recette proposée

Le [worktree d’intégration](../portal/) utilise un environnement Python indépendant, une configuration dédiée et un répertoire temporaire privé par exécution. Le portail de démonstration garde ses comptes et sa base. Aucune copie des données du laboratoire. Les ports suivants sont des propositions à contrôler avant lancement. En cas de conflit, interrompre la préparation.

| Composant | Cible Windows | Isolation |
|---|---|---|
| Portail de recette | `127.0.0.1:8766` | Un worker, SQLite propre à la recette, origine exacte |
| Proxy LiteLLM 1.115.0 | `127.0.0.1:4101` | Un worker, configuration minimale, aucun accès direct des étudiants |
| Administration privée | `127.0.0.1:4102` | Intermédiaire authentifié, routes et champs de l’ADR uniquement |
| Entrée des agents | `127.0.0.1:4103` | Filtre d’inférence, aucun chemin administratif |
| PostgreSQL 17.12 | `127.0.0.1:55433` | Cluster vide dédié, SCRAM, compte applicatif limité, migrations officielles |
| Fournisseur de test | `127.0.0.1:11436` | Réponses déterministes, aucun modèle chargé, aucune sortie vers le cloud |

La boucle locale seule ne sépare pas les processus du même compte. Réserver les secrets de recette à une identité de service dédiée et utiliser un réseau privé pour la qualification partagée. Si l’environnement ne permet pas cette séparation, limiter la recette à une démonstration locale de confiance.

Réserver les ressources avec la session parallèle. Relever les ports, les PID, l’espace libre et la mémoire avant chaque démarrage. Sur le Dell, proposer un seuil de 4 Gio disponibles avant la recette et vérifier la marge en continu. Si les ressources sont insuffisantes, reporter l’essai. Ne pas utiliser les scripts de démarrage, d’arrêt ou de restauration du laboratoire. Ne pas lancer de conteneur ni d’agent pendant les essais administratifs.

Dans le répertoire privé de recette, créer un identifiant unique d’exécution, deux identités étudiantes fictives A et B et un compte administrateur de portail. A reçoit les deux modèles, B uniquement le 1.7B. Limiter les clés temporaires à 15 minutes. Générer séparément les secrets PostgreSQL, LiteLLM et les sessions. Utiliser un coffre ou DPAPI pour les secrets nécessaires au redémarrage. Éviter les secrets dans les commandes, les journaux, les captures et les réponses HTTP autres que l’affichage unique de la clé étudiante.

## Protocole et points d’arrêt

### 1. Contrats hors ligne

Exécuter les tests HTTP avec des réponses fictives. Couvrir les schémas de la version installée, les délais, les redirections, les réponses malformées et la pagination. Vérifier l’absence de secrets dans les logs, les erreurs, les exports et le stockage du portail. Exécuter les tests du MVP, Ruff, Bandit, Gitleaks et pip-audit sur les verrous indépendants. Ouvrir une PR liée à l’issue.

### 2. Administration isolée sans inférence

Autorisation explicite requise pour lancer les services temporaires et connecter le portail au proxy de recette. Vérifier les cibles, la version, les interfaces, la séparation réseau et la disponibilité. Configurer le proxy avec les deux alias locaux et le fournisseur de test. Vérifier que les routes d’inférence ne peuvent joindre aucun moteur du laboratoire.

- Créer A et B sans clé automatique. Vérifier les rôles, les limites et les modèles retournés. Refuser toute liste de modèles vide.
- Créer une clé pour A et une pour B. Vérifier la durée, la propriété, la déduplication et la réponse expurgée. Tester les doubles soumissions et les demandes concurrentes.
- Tester les refus HTTP 401 et 403, les accès à un alias étranger, la lecture des statistiques d’autrui et les tentatives d’accès à l’administration depuis l’entrée des agents. Vérifier `GET /v1/models` depuis chaque client de test.
- Révoquer et confirmer l’absence de l’alias. Tester la perte de réponse, le redémarrage et la reprise après création échouée. Conserver un blocage si l’état final reste inconnu.

### 3. Quotas et consommation avec fournisseur déterministe

L’accord du 30 décembre 2026 couvre les requêtes synthétiques sur les deux routes avec le fournisseur déterministe isolé. Le [scénario de qualification](portal-quota-ci.md) précise les résultats et les critères de validation de la correction. Tester les deux protocoles sur une clé commune, puis les refus de modèles non autorisés. Épuiser séparément les quotas RPM et TPM, vérifier HTTP 429, renouveler dans la même fenêtre et vérifier que le refus persiste. Tester la concurrence, la réinitialisation de la fenêtre, les changements de profil, le cache et le redémarrage. Vérifier que les demandes de B ne modifient pas les compteurs de A.

Comparer les agrégats par modèle et identité avec le trafic de test après le délai d’agrégation. Vérifier les erreurs, la pagination et les périodes UTC. Marquer les données manquantes comme indisponibles. L’activation partagée exige le maintien des quotas après rotation et redémarrage.

### 3 bis. Coordination Redis et redémarrage

Le [workflow Ubuntu](../.github/workflows/portal-quotas.yml) exécute la [qualification Redis](portal-redis-validation.md) avec deux workers et un fournisseur déterministe. Vérifier les huit écoutes locales, l’authentification, les certificats, la persistance AOF et la politique sans éviction. Épuiser les quotas des deux profils, arrêter brutalement le seul processus Redis de recette et vérifier les refus 503. Recharger l’AOF et vérifier les refus 429 avant et après redémarrage des deux workers. Confirmer le retour à 200 à la fenêtre suivante.

La [procédure de récupération](adr/0013-portal-redis-coordination.md#procédure-de-récupération) impose de maintenir les admissions fermées si le journal, les marqueurs ou les compteurs divergent.

### 4. Qualification réelle

Nouvel accord requis sur la cible, la fenêtre, le nombre d’appels, les modèles et les ressources. Commencer par un seul client et des entrées fictives courtes. Vérifier la compatibilité des commandes, l’absence de trafic cloud et le routage local. Tester les deux agents successivement et documenter les mesures avec le commit, le matériel et les paramètres. Toute proposition de modification du filtre actif nécessite une validation propre.

## Retour arrière

1. Bloquer les émissions et l’accès des agents de recette. Arrêter les essais si les ressources, les droits ou les compteurs divergent.
2. Révoquer les clés temporaires par l’API privée après vérification de leur propriété. Vérifier l’absence de chaque alias et le refus des clés. En cas d’incertitude, maintenir l’instance isolée et conserver les références nécessaires à la reprise.
3. Arrêter uniquement les processus identifiés dans le manifeste de cette exécution. Vérifier la fermeture des ports de recette. Invalider les secrets temporaires et effacer les variables du processus de test.
4. Conserver uniquement les preuves expurgées. Nettoyer les données temporaires dans le périmètre approuvé après vérification des chemins et des propriétaires. Ne pas intervenir sur les bases, fichiers ou services du laboratoire.
5. Pour une future mise en service, prévoir le retour à l’artefact précédent et au mode simulation explicite. Vérifier que les clés réelles ont été révoquées avant le basculement. Une erreur de connexion ne doit jamais provoquer un basculement silencieux.
