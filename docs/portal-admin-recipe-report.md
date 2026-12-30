# Phase 11 bis — Recette d’administration isolée sans inférence

[Issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23) · [PR #24](https://github.com/farah-ben-harb/localvibecoding/pull/24) · [Protocole](portal-integration-acceptance.md)

## Verdict

Recette réussie le 30 décembre 2026 sur Windows 11. Le portail a utilisé une instance LiteLLM 1.115.0 et PostgreSQL 17.12 réellement démarrées dans un environnement isolé. Le fournisseur était simulé. **Cinq clés virtuelles temporaires ont été créées et supprimées. Les deux identités n’avaient plus de clé à la clôture.** Le contrôle final a relevé zéro port de recette ouvert.

Le rapport local expurgé `artifacts/portal-trial-cts83d0u.json` contient les étapes, les codes HTTP, les noms de champs contrôlés et les compteurs. Il reste hors Git. Aucune valeur de clé, mot de passe, adresse de base, en-tête ou réponse brute n’est nécessaire à la lecture des résultats.

## Périmètre et conditions

- Base Git `8b5f064`. Correction du calcul de durée intégrée dans `bee9e42`. Lanceur et tests de frontière dans `f4547a5`. Les ajustements de comparaison des en-têtes et de clôture postérieurs à l’exécution ont été vérifiés hors ligne.
- Python 3.12.10, profil Windows verrouillé de 151 paquets, Prisma Python 0.15.0, CLI Prisma 5.17.0, extensions LiteLLM 0.4.128. Le registre de la base temporaire contient les 286 migrations attendues, sans migration inachevée.
- Mémoire disponible au lancement de l’essai concluant de 6 152 Mio. Minimum observé de 4 503 Mio avec un échantillonnage toutes les 250 ms, au-dessus du seuil de 4 096 Mio. Le lanceur interrompt la recette si ce seuil est franchi.
- Écoutes vérifiées deux fois, avant et après redémarrage. Toutes les adresses étaient limitées à `127.0.0.1`. PostgreSQL sur 55433, LiteLLM sur 4101, canal administratif HTTPS sur 4102, entrée des agents sur 4103, portail HTTPS sur 8766 et fournisseur simulé sur 11436.
- Les deux appels au fournisseur étaient des lectures `GET /v1/models`. Le fournisseur refuse toute autre méthode ou route. Zéro requête refusée par le fournisseur pendant l’essai concluant. Aucun modèle chargé et aucune inférence, y compris pendant les essais interrompus.

## Résultats de la recette

| Contrôle | Résultat observé |
|---|---|
| 1. Identités | Deux lectures initiales `GET /v2/user/info` ont retourné 404. Deux créations `POST /user/new` ont retourné 200, avec rôle `internal_user_viewer` et création automatique de clé désactivée. Les listes de clés étaient vides. |
| 2. Modèles et quotas | A disposait des deux alias, avec 6 RPM et 2 048 TPM. B disposait uniquement de `local-qwen-1.7b`. La modification à 3 RPM et 1 024 TPM pour B a été confirmée par `POST /user/update` et relecture, HTTP 200. |
| 3. Génération | Le portail a reçu HTTP 200 pour les clés de A et B. Le client a validé l’identité, l’alias, l’empreinte, les droits et l’expiration par relecture. Le secret étudiant était réservé à la réponse de création. Les deux assistants ont accepté la même référence de A. |
| 4. Propriété | B a reçu 403 à la tentative de révocation de la clé de A. La liste de B contenait seulement sa clé. La demande d’une deuxième clé pour A a reçu 409. |
| 5. Cycle de vie | La rotation de A a révoqué l’ancienne clé avant émission. L’administrateur a révoqué B et A a révoqué sa propre clé. Une clé à durée courte, réglée à 12 secondes dans le test, a été émise avec 8 secondes de validité confirmées. Son état local est passé à expiré. Elle a ensuite été supprimée par API. |
| 6. Invalidation | `GET /v1/models` a retourné 200 pour les clés valides et 401 pour l’ancienne clé de A, la clé révoquée de B, la clé expirée et la dernière clé révoquée de A. |
| 7. Concurrence et reprise | Quatre rotations parallèles ont donné un HTTP 200 et trois HTTP 409. Une réponse de création a été volontairement perdue après le HTTP 200 de LiteLLM. Le canal a renvoyé 502, le portail 503, puis 409 pour une nouvelle émission. La réconciliation a révoqué la clé retrouvée et confirmé son absence, HTTP 200. |
| 8. Isolation | HTTP 401 sans session. HTTP 403 pour une synchronisation demandée par un étudiant, une émission demandée par l’administrateur, deux vérifications d’agent avec un alias étranger, une requête sans titre au canal privé, une route hors périmètre, un accès direct au proxy et un accès administratif depuis l’entrée des agents. |
| 9. HTTPS | Le portail et le canal privé ont refusé le certificat inconnu. Avec le certificat éphémère approuvé localement, la page de santé du portail a répondu 200 et les opérations privées ont abouti. Le certificat était limité à l’adresse de boucle locale. Aucun ajout au magasin de confiance Windows. |
| 10. Persistance | Arrêt puis redémarrage du portail, de LiteLLM et du cluster de recette, avec leurs mêmes données temporaires. La clé renouvelée et la session de A ont chacune reçu HTTP 200 après redémarrage. |
| 11. Secrets | Aucune valeur des secrets temporaires retrouvée dans les journaux PostgreSQL, le fichier de configuration, la base du portail ou le rapport expurgé. Les réponses aux contrôles de lecture, aux refus et à l’audit ont été examinées. Les journaux d’accès des serveurs étaient désactivés. |

### Codes de l’API privée et du chemin des agents

Les chiffres ci-dessous concernent la dernière exécution seulement. Les HTTP 404 sont les deux recherches initiales d’identités absentes. Le HTTP 502 injecté par le canal privé est comptabilisé séparément du HTTP 200 de génération reçu de LiteLLM.

| Requête | HTTP 200 | Autres codes |
|---|---:|---|
| GET `/v2/user/info` | 11 | 2 × 404 |
| POST `/user/new` | 2 | — |
| POST `/user/update` | 1 | — |
| GET `/key/list` | 34 | — |
| POST `/key/generate` | 5 | — |
| POST `/key/delete` | 5 | — |
| GET `/user/daily/activity` | 4 | — |
| GET `/v1/models` | 5 | 4 × 401 |

Les trois tableaux de bord et le journal ont répondu 200. Les agrégats journaliers étaient vides, comme attendu en l’absence d’inférence. Cette recette valide le contrat de lecture vide. Elle ne démontre ni les taux d’utilisation ni les quotas restants.

## Écarts et corrections

1. Le premier contrôle de chemin comparait des chaînes dont les séparateurs différaient. La vérification utilise désormais l’identité des répertoires avec `Path.samefile`.
2. Le lanceur LiteLLM de migration a dépassé 180 secondes. La commande officielle `prisma migrate deploy` a appliqué les migrations du paquet sur une base vide. Le registre a été vérifié avant démarrage du proxy.
3. Le canal privé a d’abord retourné 500. Le lanceur impose ASGI 3 et lit les en-têtes avec `Headers.getlist` de Starlette. Les refus attendus ont ensuite été observés.
4. Le proxy simulé calculait la durée au moment de la demande. LiteLLM calcule l’expiration lorsqu’il traite la requête. Une première rotation concurrente a reçu trois HTTP 409 et un HTTP 503 alors que la génération distante avait répondu 200. Le contrôle strict a bloqué la remise du secret. Les trois clés de cet essai ont été supprimées à la clôture. Le client arrondit désormais le temps restant à la baisse avec une seconde de marge supplémentaire. La rotation suivante a réussi avec un seul HTTP 200. Un test reproduit le passage à la seconde suivante en transit.

Chaque essai interrompu a été arrêté avant la relance. Les ports de recette ont été libérés. Les données temporaires ont été supprimées dans le seul répertoire de l’exécution. Le cache d’outillage et les rapports expurgés restent dans `artifacts/`.

## Reproduction et contrôle

Exécution manuelle sous Windows, depuis le worktree dédié, avec les autorisations de l’[issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23). Le lanceur utilise les binaires PostgreSQL 17.12 de `D:/localvibecoding-lab/pgsql/bin` en lecture seule et Node.js dans `C:/Program Files/nodejs`. Il vérifie la disponibilité des ports avant toute création de cluster.

```powershell
uv venv --python 3.12.10 .venv312
uv pip install --python .venv312\Scripts\python.exe --require-hashes --only-binary :all: -r config/requirements-windows.lock
uv pip check --python .venv312\Scripts\python.exe
$env:PRISMA_BINARY_CACHE_DIR = (Join-Path $PWD 'artifacts/prisma')
$env:npm_config_cache = (Join-Path $PWD 'artifacts/npm')
$env:PRISMA_HIDE_UPDATE_MESSAGE = '1'
$env:CHECKPOINT_DISABLE = '1'
$env:PRISMA_CLI_QUERY_ENGINE_TYPE = 'binary'
$env:PRISMA_CLIENT_ENGINE_TYPE = 'binary'
$env:PRISMA_GENERATE_SKIP_AUTOINSTALL = 'true'
$env:PATH = (Join-Path $PWD '.venv312/Scripts') + ';' + $env:PATH
.venv312\Scripts\python.exe -m prisma generate --schema .venv312/Lib/site-packages/litellm_proxy_extras/schema.prisma
.venv312\Scripts\python.exe -X utf8 -m scripts.portal_recipe.trial
```

Le lanceur crée, contrôle et arrête ses propres services. Les tests de frontière [sans socket](../tests/test_portal_recipe.py) et les [contrats simulés](../portal/tests/test_litellm.py) sont exécutés en CI. Les 41 tests du portail et les quatre tests de frontière ont réussi localement après correction. Ruff, Bandit, Gitleaks, actionlint et pip-audit ont été vérifiés. Les deux verrous Python du portail et du laboratoire n’ont signalé aucune vulnérabilité connue lors de l’audit.

## Limites et point d’arrêt

Le contrôle local ne valide pas l’isolation entre comptes Windows distincts, le reverse proxy Nginx en réseau partagé, ni le trafic des agents réels. Le canal des agents de recette accepte uniquement la liste des modèles. Les deux assistants ont été vérifiés par le portail sans exécuter Claude Code ni OpenCode. La persistance vérifiée concerne la session et la clé, pas les compteurs de débit.

**Qualification des quotas en attente d’autorisation.** Une recette distincte avec le fournisseur déterministe devra prouver les limites RPM et TPM, les refus 429 et le maintien des compteurs après rotation. Les services, le filtre et les secrets du laboratoire restent hors périmètre.
