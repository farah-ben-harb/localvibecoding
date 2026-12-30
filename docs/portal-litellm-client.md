# Contrat du client HTTP et workflow du portail

Phase 11 bis · [Issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23) · [ADR 0010](adr/0010-portal-litellm-integration.md)

Le client [LiteLLMClient](../portal/litellm.py) cible la version 1.115.0. Les tests utilisent `httpx.MockTransport` et un proxy fictif en mémoire. La commande `python -m portal` conserve le simulateur. Aucune option de l’interface ou variable d’environnement ne bascule vers le mode HTTP.

## Sélection du mode

La fabrique FastAPI accepte une instance explicite du client. L’origine du portail connecté doit être HTTPS. La base SQLite conserve une marque de mode. Une base de démonstration existante, y compris une base créée avant cette évolution, ne peut pas être réutilisée pour la recette. Le mode HTTP n’utilise ni les tables de consommation fictive ni les clés simulées. Les tests injectent un transport mémoire et des identifiants aléatoires. Le [lanceur de recette isolée](../scripts/portal_recipe/trial.py) injecte le client pour la durée de l’essai sur la boucle locale. Le [rapport](portal-admin-recipe-report.md) décrit les contrôles exécutés.

Le point d’administration prévu est `https://127.0.0.1:4102`, avec certificat valide pour cette adresse et chaîne de confiance vérifiée. Le client accepte une autorité de certification dédiée. L’identifiant de service est fourni au constructeur côté serveur. Un intermédiaire privé devra contrôler l’identité de service et conserver la clé maître. Le client n’ouvre aucune route d’inférence. Les commandes des agents utilisent uniquement l’entrée de recette `http://127.0.0.1:4103` en boucle locale. En environnement partagé, cette adresse devra être remplacée par une origine HTTPS approuvée.

## Contrats de gestion

Les requêtes sont faites sur une origine fixe, sans redirection, proxy hérité ou relance automatique. Délai de connexion de 2 secondes et délais de lecture, d’écriture et d’acquisition de 5 secondes par opération HTTP. Le client accepte seulement des objets JSON, sans compression ni propriétés dupliquées, dans la limite de 2 Mio. Il ne transmet ni les corps d’erreur ni les en-têtes au navigateur. Les refus 401, 403 et 429 du service sont distincts des refus de session du portail. Une erreur de gestion se traduit par une réponse générique 503.

| Route privée | Entrée | Vérification |
|---|---|---|
| GET `/v2/user/info` | `user_id` stable | Identité, rôle, absence d’équipe, modèles et quotas valides |
| POST `/user/new` | Identité, rôle `internal_user_viewer`, modèles, RPM, TPM, `auto_create_key=false`, `send_invite_email=false` | Aucun secret émis. Relecture des droits |
| POST `/user/update` | Identifiant, modèles, RPM, TPM | Aucune clé utilisable, propriétaire confirmé, relecture des valeurs |
| GET `/key/list` | Identifiant ou alias exact, `return_full_object=true`, `substring_matching=false`, 100 résultats maximum | Quantité, pagination et propriétaire. Refus des correspondances multiples |
| POST `/key/generate` | Identité, alias aléatoire, liste de modèles non vide, limites, `key_type=llm_api`, `max_parallel_requests=1`, durée bornée, rotation automatique désactivée | Secret à usage unique d’affichage, empreinte, droits, expiration et contrôle de la clé via la liste |
| POST `/key/delete` | Liste contenant un seul alias contrôlé | Réponse concordante et absence confirmée par recherche exacte |
| GET `/user/daily/activity` | Identifiant obligatoire, dates UTC, pagination | Validation des entités et de la ventilation par groupe de modèles |

Les champs sont fondés sur le code installé de LiteLLM 1.115.0, notamment `proxy/management_endpoints/internal_user_endpoints.py`, `key_management_endpoints.py`, `common_daily_activity.py` et les modèles de `types/proxy/management_endpoints`. Les formes réseau restent à vérifier pendant la recette.

## Identités et opérations

L’identifiant distant est dérivé de l’identifiant opaque du compte local. Il reste stable à travers les rotations. Un administrateur peut demander une synchronisation avec `POST /api/admin/users/{uid}/sync`. Le portail synchronise également avant chaque émission. Les modifications de profil restent locales jusqu’à cette synchronisation. En mode HTTP, les changements de droits et de quotas exigent d’abord la révocation des clés concernées. Une identité incertaine exige une vérification par l’administrateur. La vérification se limite à une lecture et ne crée aucune seconde identité.

Chaque émission ou rotation réserve une opération en SQLite avant les appels HTTP. L’index unique partiel protège les états utilisables, en cours ou incertains. L’identifiant de demande est unique par propriétaire. Le client exige aussi l’absence de clé utilisable pour cette identité côté LiteLLM. En recette, la durée maximale est de 15 minutes. Un étudiant dispose d’une seule clé commune aux deux agents.

```mermaid
sequenceDiagram
    actor E as Étudiant
    participant P as Portail
    participant S as SQLite
    participant L as API privée LiteLLM
    E->>P: Créer ou renouveler
    P->>S: Contrôler le rôle et réserver l’opération
    opt Renouvellement
        P->>L: Vérifier la propriété et révoquer
        P->>L: Confirmer la disparition
    end
    P->>L: Synchroniser l’identité et les limites
    P->>L: Vérifier les clés existantes
    P->>S: Marquer la création en cours
    P->>L: Générer avec un nouvel alias
    alt Réponse et relecture valides
        P->>S: Confirmer la clé et son expiration
        P-->>E: Affichage unique du secret
    else Réponse incertaine
        P->>S: Bloquer les émissions
        P-->>E: Vérification nécessaire
    end
```

Une réponse perdue après création ne donne jamais lieu à une nouvelle émission automatique. Si la clé est retrouvée, vérifier la propriété, la révoquer et constater son absence. Si la création est incertaine et que l’alias est absent, maintenir le blocage. Une création tardive reste possible. L’intervention administrative exige une preuve de fin d’opération. Le [protocole](portal-integration-acceptance.md) précise les conditions d’arrêt. Un redémarrage du processus local doit appeler `recover_after_restart` uniquement après avoir vérifié l’absence d’un autre worker.

## Consommation et séparation réseau

Les sept derniers jours UTC sont lus par identité. Le tableau de bord administrateur agrège les identités inscrites dans le registre du portail. Une erreur de pagination ou une incohérence entre les totaux, le propriétaire et les groupes de modèles rend le résultat indisponible. Les entrées sont projetées sur les seuls compteurs de requêtes, erreurs et tokens. Les métadonnées et identifiants de clé sont écartés. Le solde en temps réel, les dépassements de quota, la disponibilité et la latence restent indisponibles sans source adéquate.

L’assistant vérifie l’alias et les modèles via l’API privée. La possession du secret et la compatibilité des agents devront être vérifiées séparément. La configuration Nginx cible deux noms HTTPS, avec liste stricte de méthodes et chemins. Le nom du portail dessert FastAPI. Le nom des agents dessert exclusivement `GET /v1/models`, `POST /v1/messages` et `POST /v1/chat/completions`. La gestion, la supervision, les bases et les moteurs restent sur le réseau privé. Le filtrage applicatif existant doit aussi s’appliquer aux requêtes indirectes.
