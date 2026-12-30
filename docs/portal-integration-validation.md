# Rapport de validation hors ligne · Phase 11 bis

Le [rapport de recette administrative isolée](portal-admin-recipe-report.md) couvre les essais ultérieurs sur LiteLLM et PostgreSQL.

[Issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23) · [PR #24](https://github.com/farah-ben-harb/localvibecoding/pull/24) · [Contrats HTTP et workflow](portal-litellm-client.md)

## Périmètre

Contrôles du 30 décembre 2026 sous Windows, Python 3.12.10, commit applicatif `3905080` sur la base `56236d9`. Le code du paquet LiteLLM 1.115.0 a été consulté en lecture seule. La suite emploie des répertoires temporaires, des comptes fictifs, des secrets aléatoires et un transport HTTP en mémoire. Les tests d’intégration interdisent le transport réseau. Les services du laboratoire, le cluster de recette, les modèles et les clés permanentes restent hors du périmètre.

## Résultats locaux

| Vérification | Résultat |
|---|---|
| Régression du MVP | 19 tests réussis, dont le quota simulé maintenu après deux renouvellements |
| Contrats HTTP | 10 tests réussis. Méthodes autorisées, TLS, redirections, refus 401/403/429, erreurs réseau, corps invalides, identité et révocation |
| Intégration FastAPI | 11 tests réussis. Modes et bases isolés, RBAC, attribution des modèles, synchronisation, rotation concurrente, reprise et consommation |
| Ruff, Bandit, syntaxe JavaScript, validation JSON/YAML | Réussis |
| Gitleaks | Aucune fuite détectée sur les changements indexés et l’historique de la branche |
| pip-audit | Aucune vulnérabilité connue signalée pour le verrou du portail au moment de la vérification |
| GitHub Actions | [Contrôles Windows, Ubuntu et sécurité de la PR](https://github.com/farah-ben-harb/localvibecoding/pull/24/checks) |

Les 40 tests ont réussi. Starlette signale une dépréciation de son client de test avec httpx. Le verrou du portail reste celui de la démonstration. Un test de perte de réponse comptait deux fois la même requête dans le proxy fictif. La simulation distingue désormais la réception de la requête et l’exécution du traitement.

## Résultats observés

- Les requêtes HTTP utilisent l’origine d’administration fixe, les sept couples méthode et chemin autorisés et un transport sans redirection. Une réponse invalide ne déclenche pas d’appel de secours. Les tests vérifient les paramètres TLS du client sans établir de connexion.
- Les deux agents obtiennent la même référence de clé. Le secret étudiant apparaît uniquement dans la réponse de création. Les vérifications couvrent les réponses ultérieures, l’audit et les fichiers SQLite. Les données de service et les erreurs brutes sont exclues des réponses.
- Quatre rotations concurrentes aboutissent à une seule émission, trois refus HTTP 409, une seule clé utilisable et une identité inchangée. Une réponse perdue après création bloque l’émission. L’alias retrouvé est révoqué avant la reprise. Une simple absence ne débloque pas une création incertaine.
- Une identité créée malgré une réponse perdue est vérifiée par lecture administrative avant reprise. Une modification des droits exige la révocation préalable de la clé active. Le portail vérifie les valeurs transmises après synchronisation.
- Les agrégats sont filtrés par identité. Les données d’une autre identité, une pagination incohérente ou un compteur invalide rendent la consommation indisponible. Une réponse vide validée reste distincte d’une panne. Les quotas restants et les dépassements ne sont pas déduits des agrégats journaliers.

## Reproduction hors ligne

Depuis la racine du worktree, avec l’environnement dédié du [guide](portal-guide.md) et les outils de [CI](../.github/workflows/ci.yml).

```powershell
uv pip check --python .venv\Scripts\python.exe
.venv\Scripts\python.exe -m unittest discover portal/tests
ruff check portal
bandit -q -r portal -x portal/tests -ll
node --check portal/web/portal.js
python .github/ci/validate.py
pip-audit --disable-pip --require-hashes -r portal/requirements.lock
gitleaks git --log-opts='origin/main..HEAD' --redact=100 .
```

L’audit de dépendances consulte les avis de sécurité. Les tests de contrat ne nécessitent aucune infrastructure externe.

## Limites et décision

Le client transmet les RPM et TPM à l’identité et à chaque clé. Le simulateur vérifie le maintien des compteurs. Le comportement effectif de LiteLLM après rotation, redémarrage, expiration et invalidation du cache reste à prouver. Une liste d’alias incohérente ou une écriture tardive impose une vérification administrative. Les verrouillages locaux supposent un seul propriétaire des écritures de gestion.

Les réponses HTTP de la version installée, le rôle `internal_user_viewer`, les certificats, les agrégats bêta et les refus sur le canal des agents doivent être qualifiés. Le reverse proxy HTTPS, le service privé et le cluster temporaire sont des cibles de recette. Le mode connecté exige une injection explicite du client par le serveur. Le lanceur de démonstration ne comporte aucun basculement automatique.

**Point d’arrêt**. Demander l’autorisation pour la [recette d’administration isolée sans inférence](portal-integration-acceptance.md). Les essais sur les routes d’inférence et toute modification du filtre actif exigent des autorisations séparées.
