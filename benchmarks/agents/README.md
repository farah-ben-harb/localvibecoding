# Comparer les agents

Le banc Windows de phase 6 utilise le [jeu de tâches](scenarios/tasks.json), le [serveur MCP](fixture.py) et le [vérificateur](evaluator.py). Les [résultats du pilote](results/pilot/results.csv) et ceux de la [campagne](results/campaign/results.csv) sont séparés. Voir la [méthode](../../docs/agents-benchmark-methodology.md) et le [rapport](../../docs/phase6-validation.md).

## Préparer une exécution

Utiliser PowerShell 7 depuis la racine du dépôt avec un compte standard, l’environnement `.venv312` du laboratoire, les clients installés, PostgreSQL configuré et Ollama déjà actif. Vérifier la disponibilité du modèle local, l’absence d’autre agent, la RAM et les adresses d’écoute. Les commandes suivantes supposent que PostgreSQL et LiteLLM sont arrêtés.

```powershell
ollama list
ollama ps
Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory
.venv312\Scripts\python.exe scripts/postgresql.py start
.\scripts\Start-LiteLLM.ps1
Get-NetTCPConnection -LocalPort 4000,11434,5432 -State Listen | Select-Object LocalAddress,LocalPort
.venv312\Scripts\python.exe scripts/diagnose_agents.py iam
.venv312\Scripts\python.exe -m unittest discover -s tests -v
```

Vérifier que les trois ports sont sur `127.0.0.1`, que le modèle est déchargé et que les contrôles IAM passent. Exécuter le pilote, puis décider du nombre de répétitions selon la mémoire. Attendre la fin de chaque commande. Un lancement à chaud exige au moins 2 048 Mio disponibles. Le préchauffage exige 3 072 Mio et l’arrêt critique intervient sous 1 536 Mio.

```powershell
.venv312\Scripts\python.exe benchmarks/agents/benchmark_runner.py --pilot
ollama ps
.venv312\Scripts\python.exe benchmarks/agents/benchmark_runner.py --rounds 3
```

`--rounds 1` et `--rounds 2` limitent la série à 16 et 32 essais. Le lanceur écrit les résultats après chaque tentative et affiche le dossier choisi. Une nouvelle série reçoit un suffixe unique si le dossier existe. Un arrêt mémoire impose de vérifier la disponibilité avant de repartir. Les clés sont révoquées dans le bloc de sortie de chaque essai. Après interruption brutale, vérifier les identités temporaires et les fichiers DPAPI avant tout nouveau lancement.

Pour reprendre une série interrompue dans `results/campaign`, vérifier les ressources, les révocations et le maintien du protocole. Avec le même nombre de répétitions, utiliser la commande ci-dessous. Le lanceur vérifie l’ordre des essais déjà enregistrés et reprend au suivant après préchauffage. La reprise concerne uniquement ce dossier, sans suffixe. Refuser toute reprise après une anomalie réseau.

```powershell
.venv312\Scripts\python.exe benchmarks/agents/benchmark_runner.py --rounds 3 --resume
```

## Lire les résultats

Utiliser `results.json` pour les listes de statuts et de TTFT et `results.csv` pour un tableur. Les profils et les traces détaillées des outils se trouvent dans `.gateway/phase6/`, hors Git. Les seuls artefacts publiables sont les agrégats et les mesures contrôlés. Les sorties de phase 5 et 5 bis restent dans leurs fichiers d’origine.

```powershell
.venv312\Scripts\python.exe benchmarks/agents/summarize.py benchmarks/agents/results/campaign/results.json
```

Le résumé sépare les agents et l’état du modèle. Chaque médiane indique le nombre d’observations disponibles. Les résultats du pilote servent uniquement à examiner la latence selon l’état initial.

Après vérification de la révocation et du déchargement, arrêter les services démarrés pour la campagne.

```powershell
ollama ps
.\scripts\Stop-LiteLLM.ps1
.venv312\Scripts\python.exe scripts/postgresql.py stop
```

La visualisation utilise un interpréteur local disposant de Matplotlib 3.10.9. Le moteur de benchmark fonctionne sans Matplotlib. Pour une nouvelle série, remplacer `campaign` par le dossier affiché par le lanceur.

```powershell
$env:MPLCONFIGDIR = Join-Path (Get-Location) '.gateway\matplotlib'
python benchmarks/agents/plot_results.py benchmarks/agents/results/campaign/results.json
```

Le script produit `comparison.png` à côté des mesures. Les graphiques utilisent uniquement les essais à chaud de la campagne principale.
