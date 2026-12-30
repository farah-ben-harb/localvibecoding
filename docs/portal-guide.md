# Portail Self-Service AI · Démonstration locale

Le [portail](../portal/) s’exécute dans son propre environnement. L’interface et l’API sont servies sur [127.0.0.1:8765](http://127.0.0.1:8765). Le simulateur fonctionne hors ligne avec SQLite. Il n’utilise aucun secret du laboratoire. Le port est réservé avant la reprise des opérations interrompues. Si le port est déjà utilisé, le lancement échoue.

## Windows 11

Ouvrir PowerShell dans la racine du worktree. Prérequis Python 3.12.10 et uv. Les dépendances directes reprennent les versions du verrou Windows du laboratoire. Le [verrou du portail](../portal/requirements.lock) fixe aussi les dépendances transitives et leurs empreintes. L’installation initiale nécessite un accès aux paquets Python.

```powershell
uv venv --python 3.12.10 .venv
uv pip install --python .venv\Scripts\python.exe --only-binary :all: --require-hashes -r portal/requirements.lock
uv pip check --python .venv\Scripts\python.exe
.venv\Scripts\python.exe -m portal.bootstrap
.venv\Scripts\python.exe -m portal
```

L’initialisation se fait une fois. Saisir trois mots de passe distincts de 16 à 128 caractères dans l’invite masquée. Pour les démarrages suivants, exécuter uniquement la dernière commande. Arrêter le processus du portail avec Ctrl+C dans son terminal. Les données persistent dans `artifacts/portal/demo.sqlite3`, ignoré par Git. Utiliser un dossier accessible au seul compte de démonstration. Un environnement dédié évite les collisions avec `.venv312`.

## Ubuntu · Démonstration locale

Depuis le dépôt complet, avec Python 3.12.10 et uv. Vérifier la disponibilité des roues pour la plateforme avant installation.

```bash
umask 077
uv venv --python 3.12.10 .venv
uv pip install --python .venv/bin/python --only-binary :all: --require-hashes -r portal/requirements.lock
uv pip check --python .venv/bin/python
.venv/bin/python -m portal.bootstrap
.venv/bin/python -m portal
```

Le serveur utilise un seul processus. Sur une machine distante, utiliser un tunnel SSH privé vers le port 8765. Le mode partagé nécessite les prérequis [institutionnels](portal-deployment.md).

## Parcours étudiant

1. Se connecter avec `camille` pour les deux modèles ou `nora` pour le 1.7B. Le tableau de bord affiche sept jours UTC de données fictives et une fenêtre glissante de 60 secondes. Les erreurs sont incluses dans les requêtes. Le quota porte sur les requêtes acceptées et leurs tokens.
2. Consulter le catalogue. Les valeurs de disponibilité sont simulées. Les mesures réelles proviennent des [CSV versionnés](../benchmarks/models/results/benchmark_results.csv) du 24 décembre 2026. La validation correspond aux critères des scénarios. Le taux de succès API mesure la fin de la requête. Les médianes de débit, TTFT et latence concernent les appels réussis. Les conditions sont détaillées dans le [rapport](../benchmarks/models/results/benchmark_report.md).
3. Dans **Clés virtuelles**, choisir une durée de 1, 7 ou 30 jours. Copier le secret dans un gestionnaire sécurisé avant de fermer la fenêtre. La référence visible ensuite est l’alias public. Un secret perdu impose un renouvellement. Ne jamais coller une clé de démonstration dans le gateway actif.
4. Dans **Configurer un agent**, choisir Claude Code ou OpenCode, un modèle, la clé active et le système. La même clé couvre les deux agents. Le bouton de test vérifie l’alias et les droits dans le simulateur. Il ne valide pas la possession du secret en terminal.
5. Les commandes sont destinées à une future connexion autorisée. Elles créent un fichier de paramètres sans secret dans un répertoire vide et demandent la clé dans le terminal. Utiliser PowerShell 7.4+, Bash ou Zsh. La variable reste dans le processus du terminal. Effacer la variable après usage et fermer le terminal dédié. Utiliser les paramètres Claude avec `--settings ./claude-settings.json --strict-mcp-config` et OpenCode avec `--standalone --agent lab`. Les clients doivent être qualifiés avant tout usage réel.

## Administration

Le compte `admin` peut créer des étudiants, modifier les accès, suspendre les comptes et définir les quotas du profil étudiant ou des exceptions individuelles. Les comptes ont des identifiants stables, distincts des noms affichés. Révoquer la clé active avant de réduire les droits ou suspendre un compte. Une modification des accès invalide les sessions. Les changements de quota s’appliquent aux compteurs existants.

Le journal présente les 100 derniers événements. Les liens Grafana et Prometheus sont réservés au profil administrateur dans l’interface. Les services appliquent leurs propres restrictions. Les données de supervision réelle sont affichées comme indisponibles.

## Reprise après erreur

- **Échec confirmé après révocation**. L’ancienne clé reste révoquée. Actualiser le tableau, rétablir la disponibilité du simulateur puis utiliser **Créer une clé** avec un nouvel identifiant d’opération. Les compteurs restent liés au compte.
- **Réponse incertaine**. L’état **À vérifier** bloque toute nouvelle émission. Utiliser **Vérifier et révoquer**. Le simulateur vérifie l’identité associée à l’alias, supprime la clé retrouvée et confirme son absence. Si la vérification échoue, conserver le blocage. Une réponse perdue après création ne permet jamais de réafficher le secret.
- **Arrêt brutal**. Relancer le portail après avoir vérifié que le processus précédent est arrêté. Les états transitoires passent à **À vérifier**. Suivre la procédure ci-dessus. En cas de divergence de propriétaire, interrompre la reprise et examiner les références locales avec l’administrateur.
- **Réponse perdue côté navigateur**. Actualiser la liste avant toute action. Si la clé apparaît active mais que le secret a été perdu, renouveler. Les doublons d’une même opération retournent HTTP 409.

Les procédures concernent exclusivement la base de démonstration. Pour une intégration réelle, une absence constatée à un instant donné ne suffit pas à exclure un traitement tardif. Le protocole de [recette](portal-acceptance.md) exige une preuve de fin d’opération.
