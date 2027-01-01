# Cible Ubuntu et identité institutionnelle

Statut proposé. La [démonstration Ubuntu](portal-guide.md) utilise SQLite en boucle locale. Le déploiement partagé nécessite une validation de la propriétaire et de l’ESIGELEC.

## Profil de qualification retenu

Le [guide Ubuntu](ubuntu-deployment.md) et l’[ADR 0018](adr/0018-ubuntu-deployment.md)
définissent le profil du candidat. Il conserve SQLite pour le portail avec un
seul processus FastAPI. PostgreSQL est dédié à LiteLLM. La migration du
portail vers PostgreSQL décrite ci-dessous est une évolution pour le
déploiement partagé avec plusieurs processus. Elle demande une recette
spécifique avant toute extension.

## Déploiement partagé

1. Créer un compte de service dédié sans accès au répertoire de la session Windows. Installer le verrou Python du portail dans un environnement isolé. Vérifier la compatibilité des dépendances sur l’architecture cible.
2. Prévoir une base PostgreSQL dédiée au portail avec un rôle applicatif limité à ses données, une identité de migration distincte, des sauvegardes chiffrées et des tests de restauration. Porter les transactions SQLite vers PostgreSQL avec verrou de ligne par étudiant, index unique partiel des clés actives et déduplication persistante. Prévoir une file de réconciliation pour les opérations interrompues. Le pilote et les migrations restent à développer.
3. Déployer FastAPI sur une interface privée ou sur la boucle locale. Le reverse proxy terminera TLS, limitera les corps à 8 Kio pour les API du portail et transmettra le nom d’hôte canonique. Configurer l’origine HTTPS exacte et le cookie Secure. Restreindre les en-têtes transférés aux proxys de confiance. Appliquer HSTS après validation du domaine et des certificats. Réserver les routes d’administration, les métriques et les interfaces de supervision aux réseaux et identités autorisés.
4. Pour les agents distants, prévoir une URL HTTPS distincte de celle du portail. Publier uniquement les routes d’inférence locales approuvées et la liste des modèles. Bloquer les accès directs à Ollama ou vLLM. Limiter la sortie réseau aux destinations nécessaires et vérifier les politiques des agents. Utiliser le [guide GPU](gpu-deployment-guide.md) pour la qualification de capacité.
5. Prévoir une rotation des secrets dans un coffre accessible uniquement au service d’administration. Limiter les journaux aux événements structurés, définir la rétention avec l’établissement et tester la suppression des comptes. Désactiver les comptes de démonstration dans la cible institutionnelle.

## Contrat OIDC proposé

Demander au fournisseur autorisé l’issuer, l’identifiant du client, les URL de redirection et les règles de groupes. Prévoir un client confidentiel côté serveur et le flux Authorization Code avec PKCE S256. Réserver les routes `/auth/oidc/start` et `/auth/oidc/callback` à cette intégration. Le navigateur recevra uniquement une session opaque.

Valider la découverte et les clés JWKS depuis l’issuer approuvé. Vérifier signature, algorithme autorisé, issuer, audience, expiration, état et nonce. Consommer les paramètres de corrélation une seule fois. Lier le couple issuer et subject à l’identifiant interne stable. Prévoir une attribution administrateur par liste approuvée. Un domaine de messagerie ne confère aucun rôle. Refuser les comptes inconnus ou suspendus. Révoquer les sessions à la déconnexion et lors d’un changement de droits. Tester un fournisseur fictif avant toute intégration institutionnelle.

## Accès aux API LiteLLM

La version installée 1.115.0 accepte la génération et la révocation par alias. Le [filtre](../scripts/gateway.py) autorise déjà les deux POST protégés par la clé maître. Le [client HTTP](portal-litellm-client.md) est testé hors ligne avec un transport simulé. Son activation exige des identités dédiées et un secret serveur avec le périmètre le plus réduit possible. Le backend devra valider l’alias, le propriétaire, les modèles et l’expiration de chaque réponse. La rotation native est réservée à Enterprise selon la [validation locale](iam-and-virtual-keys.md).

La gestion des utilisateurs et les API de consommation sont actuellement bloquées. Après étude et accord séparé, proposer un accès administratif privé restreint à la création et mise à jour des identités du portail et à une lecture d’agrégats bornés par identité et période. Limiter la recherche d’alias à ceux créés par le portail. Exclure les corps de requête, secrets et traces de conversation. La supervision globale pourra utiliser les [séries existantes](monitoring-metrics.md) avec des requêtes fixes côté serveur.

Les compteurs par identité doivent être appliqués sur le chemin d’inférence, y compris après rotation ou redémarrage. L’ouverture à plusieurs clés suppose une preuve de cumul RPM et TPM, ainsi qu’une limite de concurrence par identité. Suspendre l’émission réelle si ces garanties sont absentes. Une vérification de quota uniquement dans l’interface serait contournable via les agents.

## Profil d’exploitation local

Le [profil](../config/portal-litellm.yaml) et le [module d’admission](../scripts/portal_runtime.py) forment une unité de déploiement. Utiliser un environnement de processus dédié, avec les paramètres réseau restrictifs de la recette. Le worker exige une autorité de confiance Redis, un mot de passe de coordination et un marqueur d’instance. Préparer l’instance conformément à l’[ADR 0013](adr/0013-portal-redis-coordination.md) et contrôler la relecture du journal avant d’autoriser le nouveau processus Redis.

| Processus | Commande | Données injectées |
|---|---|---|
| Worker 4101 | `python -m scripts.portal_runtime worker` | `PORTAL_CHANNEL`, `LITELLM_MASTER_KEY`, `DATABASE_URL`, `PORTAL_REDIS_CA`, `PORTAL_REDIS_PASSWORD`, `PORTAL_REDIS_MARKER` |
| Entrée agents 4103 | `python -m scripts.portal_runtime agents` | `PORTAL_CHANNEL` uniquement |

Le titre de canal commun doit être aléatoire, de longueur minimale 32 caractères et réservé aux processus de confiance. Le worker vérifie le rôle et la destination PostgreSQL du cluster dédié. Les clients utilisent seulement leurs clés virtuelles. Le canal administratif privé du portail doit être provisionné séparément. Le lancement local complet est décrit dans le [rapport 11 quater](portal-e2e-validation.md).
