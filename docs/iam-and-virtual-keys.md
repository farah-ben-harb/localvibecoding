# Identités et clés virtuelles

La clé maître est réservée à l’administration et aux contrôles. Les deux profils sont destinés aux futurs clients. Leurs secrets sont chiffrés par DPAPI dans `.gateway/`. L’API [LiteLLM](https://docs.litellm.ai/docs/proxy/virtual_keys) applique les restrictions.

| Profil | Modèle autorisé | RPM | TPM | Requêtes simultanées |
|---|---|---:|---:|---:|
| OpenCode | `local-qwen-1.7b` | 6 | 2048 | 1 |
| Claude Code | `local-qwen-4b` | 2 | 1024 | 1 |

Le 4B a un quota inférieur pour limiter la pression mémoire. Ces quotas par clé sont des limites initiales pour les essais. Deux clients peuvent solliciter le poste simultanément. Les fenêtres de débit en mémoire peuvent repartir à zéro au redémarrage.

## Administration

Les clés existent déjà sur le poste. Utiliser `create` seulement pour un profil absent. Les commandes suivantes illustrent des opérations distinctes.

```powershell
.venv312\Scripts\python.exe scripts/iam.py create opencode
.venv312\Scripts\python.exe scripts/iam.py create claude-code
.venv312\Scripts\python.exe scripts/iam.py rotate opencode
.venv312\Scripts\python.exe scripts/iam.py revoke claude-code
.venv312\Scripts\python.exe scripts/postgresql.py usage
.venv312\Scripts\python.exe scripts/iam.py validate
```

Le filtre exige la clé maître pour les routes POST `/key/generate` et `/key/delete`. La rotation native `/key/regenerate` a renvoyé 500. Le code de LiteLLM 1.115.0 réserve cette fonction aux licences Enterprise. Le script crée une nouvelle clé avec les mêmes limites, conserve une copie DPAPI de l’ancienne, remplace le fichier actif, révoque l’ancienne et vérifie les deux statuts. Le suffixe d’alias distingue les générations dans les compteurs.

La rotation comporte une courte période de coexistence. En cas d’interruption, suspendre les usages et vérifier la présence de `*-previous.secret` avant toute nouvelle rotation. Révoquer l’ancienne identité via l’API administrateur en utilisant le secret déchiffré uniquement en mémoire. La commande `validate` crée des clés temporaires, vérifie les refus et les révoque.

La consommation utilise les compteurs de `LiteLLM_SpendLogs` groupés par alias. Le suivi inclut les requêtes et les tokens. Les valeurs de coût monétaire dépendent du modèle et de ses tarifs configurés. La journalisation des conversations reste désactivée.
