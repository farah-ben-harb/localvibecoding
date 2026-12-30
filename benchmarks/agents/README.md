# Comparer les agents

## Linux — préparation hors ligne

Le [lanceur Linux](linux_runner.py) réutilise le plan, les fixtures et les verdicts Windows. Depuis la racine du dépôt, ces commandes préparent le plan sans démarrer de client, ouvrir de port ou contacter un service. Elles fonctionnent avec Python 3.12 et les dépendances du [profil portable](../../.github/ci/requirements-portable.lock).

```bash
python -B -m benchmarks.agents.linux_runner --rounds 3 --model lab-gpu \
  --gpu 0 1 --gateway-port 4300 --engine-port 8300 --relay-port 0
python -B -m benchmarks.agents.linux_runner --pilot-pair 1
python -B -m unittest discover -s tests -p test_linux_agent_benchmark.py
```

Le plan contient 48 essais par configuration pour trois répétitions, ou deux essais par paire pilote. Les ports 4300 et 8300 illustrent un choix possible. Les valeurs par défaut sont 4000 et 8000. Le relais utilise un port dynamique avec `0`. Un port explicite doit être libre. Les trois ports doivent être distincts. La sortie JSON décrit le plan, sans résultats de mesure.

### Conditions pour une campagne autorisée

Attendre l’accord sur le [protocole machine 5](../../docs/machine5-agent-benchmark.md) et la réservation d’un namespace réseau dédié ne contenant que `lo`. Le lanceur ne crée pas de namespace et ne démarre pas de serveur. L’opérateur fournit une instance LiteLLM protégée et un moteur vLLM préalablement configurés sur la boucle locale, avec le même alias et un contexte déclaré de 4 096 tokens. Vérifier les versions de `git`, `claude`, `opencode` et `nvidia-smi`. Réserver les indices physiques passés à `--gpu`.

L’exécution nécessite `--run`, un nouveau répertoire privé `--output` hors des résultats historiques et `--admin-fd` pour un descripteur de tube privé supérieur à 2. Le provisionneur transmet une ligne contenant l’identité d’administration à ce tube. Ne jamais placer la valeur dans la commande, un fichier, le profil ou la sortie standard. Le lanceur ferme le descripteur avant de créer les processus clients.

Le superviseur crée une clé virtuelle limitée au modèle pour chaque essai et vérifie son refus après révocation. Le relais fournit au client un jeton local aléatoire valable pour cette tentative seulement. Il n’accepte que la route de l’agent et les outils autorisés par le scénario. La surveillance des connexions complète l’isolation du réseau. Voir [ADR 0012](../../docs/adr/0012-linux-agent-benchmark.md).

La campagne principale préchauffe le modèle hors score. Pour les deux paires pilotes, exécuter `--pilot-pair 1` puis `--pilot-pair 2` dans des répertoires distincts, chaque fois sur un moteur de test récemment démarré par l’opérateur. Le lanceur ne redémarre jamais le moteur. La condition `cold` désigne la première inférence après disponibilité de vLLM.

Le superviseur mesure les ressources avant, pendant et après chaque tentative. Il vise un relevé par seconde, selon le temps de réponse des sondes. `--vram-limit` fixe la fraction de mémoire totale admise par GPU, 0,90 par défaut. Une mesure de VRAM obligatoire absente interrompt la campagne. Les métriques facultatives absentes restent à `null`. Les arrêts de sécurité interrompent la série. Les résultats des essais déjà terminés sont conservés.

Les fichiers `results.json` et `results.csv` sont mis à jour après chaque tentative. Le champ `gpu` contient les valeurs par carte, en Mio, pourcentage, degrés Celsius et watts. Le CSV encode les listes et objets en JSON. Le champ `ttft` mesure le premier texte visible côté relais. Les délais des appels d’outils figurent dans `tool_ttft_all`. Les compteurs de tokens absents ne sont pas remplacés par des zéros. Les données brutes des clients et les dossiers temporaires ne sont pas publiés.

## Windows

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
