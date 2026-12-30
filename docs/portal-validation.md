# Rapport de sécurité et de validation · Mission 11

Périmètre du 30 décembre 2026 sur Windows 11, Python 3.12.10, [issue #21](https://github.com/farah-ben-harb/localvibecoding/issues/21). Base Git `a7b140d`. Les vérifications portent sur la démonstration isolée. Les tests utilisent une base temporaire, des mots de passe aléatoires et un transport HTTP simulé.

| Contrôle | Résultat local |
|---|---|
| Portail, unittest | 19 tests réussis, dont sessions, CSRF, isolation, refus 401/403/429, réponses perdues, rotation et reprise |
| Suite portable du laboratoire | 33 tests réussis |
| Chromium avec Playwright | Connexion, catalogue, émission et masquage, paramètres des deux agents, test simulé, tableaux de bord, audit, révocation administrateur. Captures à 1 440 et 390 px |
| Ruff, Bandit, actionlint, validation JSON/YAML, syntaxe JavaScript | Contrôles réussis |
| Gitleaks 8.30.1 | Contrôle des changements indexés et de l’historique de branche |
| pip-audit 2.10.1 | Aucune vulnérabilité connue signalée pour le verrou du portail lors du contrôle |
| Dépendances | 17 paquets, contrôle de cohérence réussi |

Le contrôle Bandit a signalé un assemblage de conditions SQL. La requête utilise désormais des paramètres liés. Le graphique débordait de son conteneur sur les premières captures. La hauteur de la grille a été corrigée et les deux formats ont été revérifiés. Le client de test Starlette émet un avertissement de dépréciation pour httpx. Le verrou conserve la version du laboratoire.

## Reproduction

Depuis la racine du worktree, après installation du [portail](portal-guide.md). Les outils de sécurité sont listés dans [requirements-tools.in](../.github/ci/requirements-tools.in). Utiliser un environnement d’outils distinct.

```powershell
.venv\Scripts\python.exe -m unittest discover portal/tests
ruff check portal
bandit -q -r portal -x portal/tests -ll
node --check portal/web/portal.js
pip-audit --disable-pip --require-hashes -r portal/requirements.lock
gitleaks git --log-opts='origin/main..HEAD' --redact=100 .
```

La [CI](../.github/workflows/ci.yml) exécute la suite du portail dans un environnement distinct du laboratoire sur Windows et Ubuntu. Les captures locales sont exclues de Git. Les tests automatisés contrôlent le contenu des réponses et de la base sans exporter les secrets.

## Limites

L’authentification locale repose sur scrypt, des cookies HttpOnly et SameSite strict, le contrôle d’origine et un jeton CSRF. La durée de session est d’une heure. Le cookie Secure dépend d’une origine HTTPS. La restriction des connexions s’applique à l’ensemble du processus local. Un compte Windows compromis expose les données de démonstration. La rétention et l’isolation institutionnelles sont à définir.

L’index unique partiel réserve une seule clé utilisable ou en cours de traitement. Les compteurs glissants sont liés au propriétaire. Les réponses incertaines bloquent l’émission jusqu’à vérification. La réconciliation est sûre dans le simulateur synchrone. La latence et la disponibilité réelles du gateway sont inconnues. L’historique du tableau de bord est fictif. Le catalogue utilise des mesures historiques réelles. La compatibilité des commandes avec les clients réels et les garanties de quotas du gateway restent à qualifier.

La [recette réelle](portal-acceptance.md), le déploiement partagé, le SSO et l’intégration des agrégats nécessitent des autorisations distinctes. Les essais ne sollicitent aucun modèle ni service du laboratoire.
