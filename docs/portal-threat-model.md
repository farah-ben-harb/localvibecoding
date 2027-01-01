# Modèle de menace du portail

Les actifs sont les sessions, les droits, les secrets émis une fois et les données de consommation. Le navigateur, le compte Windows, le stockage et l’API du gateway constituent des frontières distinctes.

| Menace | Contrôle du MVP | Risque résiduel |
|---|---|---|
| Vol de session ou requête intersite | Cookie HttpOnly, SameSite strict, origine contrôlée, jeton CSRF, expiration | HTTPS et cookie Secure requis pour le réseau |
| Accès à une autre identité | Rôle et propriétaire résolus côté serveur, alias générés, droits revérifiés | Le compte administrateur doit être protégé |
| Fuite de secret | Affichage unique, réponses sans cache, audit structuré, scripts par variables | Presse-papiers, extensions et processus du même compte |
| Contournement des limites | Compteurs par identité et réservation atomique, révocation préalable | Vérifier le comportement réel de LiteLLM avant activation |
| Réponse perdue ou doublon | Identifiant d’opération, état durable, blocage et réconciliation | Une interruption brutale peut nécessiter un contrôle hors ligne |
| Accès direct aux services | Boucle locale et séparation des données | Le poste partagé nécessite isolation réseau et comptes distincts |
| Fuite par les métriques | Agrégats autorisés, accès administrateur, absence de prompts | Les services de supervision exigent leurs propres contrôles |

Les données de démonstration sont fictives. Un acteur qui contrôle le compte Windows peut accéder aux fichiers locaux. Le déploiement institutionnel devra isoler les comptes de service et contrôler l’accès direct aux moteurs.

## Phase 11 bis — Canal HTTP privé

| Menace | Contrôle hors ligne | Vérification restante |
|---|---|---|
| Fuite de la clé maître ou d’un jeton | Authentification serveur, origine fixe, TLS, aucun corps brut remonté, stockage des références uniquement | Vérifier les journaux du proxy, la configuration TLS et le coffre de recette |
| Confusion de compte ou élévation de privilège | Identité stable, rôle restreint, relecture des droits, isolation des agrégats | Qualifier les rôles et restrictions réels sur les deux protocoles |
| Alias partagé ou réattribué | Correspondance exacte et contrôle du propriétaire avant suppression, puis relecture | Réserver les écritures au seul service de gestion |
| Doublon ou réponse perdue | Réservation persistante, index unique, blocage après incident et relecture | Confirmer la fin des écritures tardives avant récupération |
| Contournement du quota par rotation | Même identité, limites par utilisateur et par clé, révocation préalable | Cumul confirmé après rotation. La [qualification Redis](portal-redis-validation.md) couvre la perte observée lors du [redémarrage sans Redis](portal-quota-ci.md). |
| Données partielles ou attribuées à autrui | Validation des entités, des totaux et de la pagination | Qualifier les agrégats bêta et leur délai de consolidation |
| Exposition de l’administration | Liste des sept routes du client et séparation des origines | Tester les refus Nginx et l’isolation réseau avant ouverture |

L’[ADR 0010](adr/0010-portal-litellm-integration.md) décrit les frontières. Le [rapport hors ligne](portal-integration-validation.md) et la [recette administrative isolée](portal-admin-recipe-report.md) documentent les contrôles exécutés et les limites restantes.

## Phase 11 ter — Coordination des quotas

| Menace | Contrôle en recette | Limite restante |
|---|---|---|
| Contournement par répartition entre workers | Compteurs Redis communs par identité et clé, refus 429 constatés sur les deux workers | Rejouer sur la topologie cible |
| Redis indisponible ou mal configuré | Contrôle du marqueur et de l’identifiant du processus avant admission, refus 503 du canal ou du limiteur natif | Tester une partition réseau et une interruption pendant une réservation |
| Relecture partielle | AOF synchronisé, troncature refusée, contrôle des erreurs et des entrées avant réactivation | Vérifier les sauvegardes et la restauration après perte de disque |
| Accès au stockage de coordination | TLS avec vérification du serveur, ACL, compte par défaut désactivé, secrets distincts | Protéger les supports et les sauvegardes en environnement partagé |
| Éviction ou saturation | Limite mémoire et politique `noeviction` | Tester l’épuisement de la capacité et les refus d’écriture |

La [recette Ubuntu](portal-redis-validation.md) et l’[ADR 0013](adr/0013-portal-redis-coordination.md) décrivent les preuves et la récupération.

## Phase 11 quater — Agents et exploitation locale

| Risque | Protection | Limite de validation |
|---|---|---|
| Perte de coordination | Vérification du marqueur et du processus Redis avant chaque génération, refus natif en complément | Panne entre requêtes testée sur Ubuntu |
| Détournement du fournisseur | Origine fixe, modèle unique, contrôle des champs des requêtes, absence de repli configuré | Flux Ollama CPU vérifié sur Ubuntu. Profil vLLM à qualifier. |
| Accès administratif par un agent | Contrôle du canal et refus de la clé maître sur les routes agents | Contrats hors ligne et recette Ubuntu |
| Écriture via MCP | Configuration isolée, outil stdio `get_number` seul, contrôle des appels | Appel vérifié avec Claude Code. Requalification OpenCode en attente. |
| Fuite de données dans les profils | Répertoire privé temporaire, clé par environnement, sorties analysées en mémoire | Vérifier les traces des clients lors de la recette réelle |

Les variables de proxy et l’observation des connexions ne remplacent pas un filtrage réseau sortant. L’ouverture partagée exige des règles de sortie explicites et une qualification sur la cible.

## Profil institutionnel envisagé

| Frontière | Contrôle | Vérification locale requise |
| --- | --- | --- |
| Réseau étudiant | Nginx restreint le nom, les méthodes et les routes. Les backends écoutent en boucle locale. | Vérifier les règles réseau, les comptes locaux, le NAT et IPv6. |
| Identité | Émetteur HTTPS configuré, signature RS256, nonce, état à usage unique, PKCE et association du sujet. | Vérifier le contrat réel, les droits et la désactivation. |
| Accès au moteur | Jeton dédié, route locale fixe et absence de repli cloud. | Contrôler les sorties et les appels directs depuis tous les réseaux. |
| Télémétrie | Statuts et catégories bornés, absence de prompts dans les labels, gestion privée. | Contrôler l'accès Grafana, les journaux et la durée de conservation. |
| Reprise après incident | Manifestes, volume neuf, AOF et validation explicite du nouveau processus Redis. | Vérifier les copies de confiance, les permissions et la révocation des clés restaurées. |
| Ressources partagées | Quotas par identité et limite de connexions Nginx. | Vérifier la saturation et les effets d'une adresse IP commune. |

Les [contrôles sur site](esigelec-acceptance.md) complètent les recettes
isolées. La [qualification CPU](portal-e2e-ubuntu.md) a exercé MCP avec
Claude Code. L'échec de contenu OpenCode reste consigné.
