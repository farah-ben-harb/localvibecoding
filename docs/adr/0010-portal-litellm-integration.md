# ADR 0010 — Accès privé aux API LiteLLM du portail

Décision validée pour le développement hors ligne dans [l’issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23). Analyse statique de LiteLLM 1.115.0 installé et du commit `56236d9`. La [recette isolée](../portal-integration-acceptance.md) reste soumise à autorisation. Le mode simulé de l’[ADR 0009](0009-self-service-portal.md) demeure le mode par défaut.

## Contexte

Le [filtre Windows](../../scripts/gateway.py) autorise déjà la génération et la révocation avec la clé maître. Il bloque la gestion des identités, la recherche d’alias et les agrégats par utilisateur. Les [métriques](../monitoring-metrics.md) ne contiennent pas d’identifiants étudiants. Le [simulateur](../../portal/gateway.py) conserve les compteurs dans SQLite et peut vérifier un alias sans secret. Le client réel devra utiliser les API supportées. Une clé perdue ne peut pas être restituée.

## Options

L’ouverture générale des routes administratives exposerait des opérations de gestion et des métadonnées. Une lecture directe de PostgreSQL introduirait une dépendance aux tables internes. L’accès privé à un petit ensemble de routes versionnées permet de contrôler chaque opération et de conserver le filtre actuel du laboratoire.

## Décision

Prévoir un client HTTP dédié dans le backend, avec origine fixe, validation TLS pour les connexions réseau, délais bornés, redirections et proxies d’environnement désactivés. Restreindre les méthodes, chemins, paramètres et schémas de réponse. Écarter les réponses brutes de l’audit et des journaux. Aucun repli automatique vers une autre cible ou vers le simulateur. En mode réel, une donnée absente s’affiche comme indisponible.

```mermaid
flowchart LR
  B[Navigateur] -->|HTTPS| R[Reverse proxy]
  A[Claude Code / OpenCode] -->|HTTPS + clé étudiante| R
  R -->|Portail uniquement| P[FastAPI]
  R -->|Liste des modèles et deux routes d’inférence| F[Filtre d’inférence]
  P -->|Accès privé authentifié| M[Administration restreinte]
  F --> L[LiteLLM]
  M --> L
  L --> D[(PostgreSQL LiteLLM)]
  L --> E[Ollama ou vLLM local]
  P --> S[(Stockage du portail)]
  P -->|Agrégats techniques privés| T[Prometheus]
```

Sous Ubuntu, prévoir deux noms HTTPS distincts pour le portail et l’API des agents. Utiliser une liste explicite de chemins et de méthodes. Le réseau étudiant ne doit pouvoir atteindre ni les ports internes, ni le canal administratif, ni les moteurs. L’accès privé exige une identité de service et une restriction réseau indépendante. Le reverse proxy conserve les contrôles de format, de taille, de modèle et d’outils du [protocole actuel](../../scripts/agent_protocol.py). Le portail n’accepte aucune URL de gateway fourni par le navigateur.

### Contrat HTTP proposé

Les chemins ci-dessous concernent une **instance de recette séparée**. Aucune modification du filtre actif. Les références sont relatives au paquet Python `litellm/proxy` de la version installée.

| Méthode et route | Usage et restrictions | Référence |
|---|---|---|
| POST `/user/new` | Identifiant stable opaque, rôle étudiant de moindre privilège à qualifier, modèles explicites, RPM et TPM. Imposer `auto_create_key=false` et `send_invite_email=false`. | `management_endpoints/internal_user_endpoints.py`, fonction `new_user` |
| GET `/v2/user/info` | Lecture d’une seule identité, vérification des droits effectifs et des quotas après écriture. | `user_info_v2` |
| POST `/user/update` | Modification limitée aux modèles et quotas de l’identité gérée. Révoquer avant réduction des droits ou suspension. | `internal_user_endpoints.py` |
| GET `/key/list` | Recherche exacte par alias, sans correspondance partielle, sans expansion, avec `return_full_object=true` et pagination bornée. Comparer le propriétaire côté serveur et rejeter tout résultat ambigu. | `management_endpoints/key_management_endpoints.py`, `list_keys` |
| GET `/user/daily/activity` | Période bornée, identifiant obligatoire, pagination, projection des compteurs journaliers. API bêta à tester à chaque changement de version. | `get_user_daily_activity` |
| POST `/key/generate` | Route existante. Un seul alias aléatoire, `user_id`, modèles autorisés, durée, `key_type=llm_api`, limites par clé et concurrence maximale de 1. | `key_management_endpoints.py` |
| POST `/key/delete` | Route existante. Un seul alias après contrôle de propriété et d’unicité. Confirmer l’absence avant renouvellement. | `delete_key_aliases` |

Les cinq premières routes sont les extensions privées proposées. La lecture d’alias doit détecter les collisions même entre propriétaires. Le service peut demander une correspondance exacte par alias seul, puis contrôler le propriétaire de l’unique résultat avant toute action. Interdire les recherches libres et les listes sans filtre. `/key/delete` résout tous les enregistrements associés aux alias transmis. Son champ `deleted_keys` reprend les alias demandés. Il ne prouve pas à lui seul la révocation effective. Un seul service doit pouvoir modifier les alias du portail.

Réserver `GET /v1/models`, `POST /v1/chat/completions` et `POST /v1/messages` aux clients authentifiés. Le filtrage des chemins s’applique aussi aux clés de type `llm_api`. Vérifier en recette la compatibilité de ce type avec les deux agents et la liste des modèles. Le test de connexion du portail ne doit pas prétendre prouver la possession d’une clé dont il ne conserve pas le secret. Pour cette preuve, utiliser une requête locale du client avec sa variable d’environnement après autorisation.

### Identité et cycle de vie

Établir la correspondance entre l’identifiant interne du portail et un `user_id` stable limité à l’environnement. Ne pas utiliser le nom, l’adresse électronique, un en-tête choisi par le client ou l’alias d’une clé comme identité. Conserver cette correspondance à travers les rotations et les changements de profil. Refuser une liste de modèles vide, car elle peut donner accès à tous les modèles.

Évaluer `internal_user_viewer` en recette pour éviter les privilèges de gestion. En cas d’incompatibilité, suspendre l’émission jusqu’à validation d’un autre rôle. Appliquer le moindre privilège au canal administratif. Si la version exige la clé maître, la réserver à un composant privé de gestion, sous identité de service distincte. La clé maître ne transite jamais vers le navigateur. Les secrets temporaires sont injectés en mémoire et exclus des arguments, traces, fichiers suivis et réponses d’erreur.

La réservation d’une opération, l’index d’unicité et la déduplication restent persistants. Vérifier la réponse de génération avant affichage unique de la clé étudiante. Conserver seulement la référence de gestion, les droits et l’expiration. Interdire toute nouvelle émission pendant une opération incertaine. Une absence ponctuelle ne suffit pas à exclure une création tardive. Confirmer la fin du traitement, vérifier la propriété, puis réconcilier. Si la révocation est confirmée et la création échoue, permettre une nouvelle demande avec un identifiant distinct.

### Quotas et consommation

Le code d’authentification `auth/user_api_key_auth.py` transporte des limites d’utilisateur. Le limiteur historique `hooks/parallel_request_limiter.py` distingue les compteurs de clé et d’utilisateur. La présence de ces champs ne garantit pas le comportement du limiteur actif. Vérifier le cumul dans les deux protocoles, les fenêtres de débit, les invalidations de cache et les redémarrages. Si le cumul est insuffisant, exiger un contrôle persistant par identité sur le chemin d’inférence ou bloquer la mise en service. Les compteurs de l’interface ne peuvent pas assurer cette protection.

Le tableau de bord consomme les agrégats par jour, modèle et identité. Conserver seulement les requêtes, erreurs, tokens d’entrée et de sortie et les dimensions autorisées. Écarter les clés, métadonnées et identifiants étrangers. Pour le gestionnaire, agréger les identités inscrites au portail. Utiliser Prometheus pour les indicateurs globaux, avec périmètre et période explicites. Une série journalière ne permet pas de déduire le solde d’une fenêtre de 60 secondes. Afficher ce solde comme indisponible sans source appropriée.

L’[ADR 0013](0013-portal-redis-coordination.md) précise la coordination persistante et les contrôles d’admission après une panne. Le [rapport de qualification Redis](../portal-redis-validation.md) présente les mesures.

## Conséquences

Le [contrat implémenté](../portal-litellm-client.md) et le [rapport de validation](../portal-integration-validation.md) décrivent les contrôles hors ligne.

L’intégration exige des tests de contrat sur les deux transports. L’activation dépend des preuves d’isolation, de révocation, de quotas et de reprise. Les bases de démonstration et de recette ne sont jamais partagées. Le [protocole de recette](../portal-integration-acceptance.md) précise les points d’arrêt et la marche arrière.

## État du candidat v1.1.0-rc.1

Recette administrative et intégration du portail qualifiées sur Ubuntu. [PR #24](https://github.com/farah-ben-harb/localvibecoding/pull/24) · [Preuves et limites](../portal-admin-recipe-report.md) · [Rapport de synthèse](../esigelec-final-report.md).
