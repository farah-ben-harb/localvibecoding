# Diagnostic des agents locaux

Le [rapport de phase 5 bis](../phase5-validation.md) contient les résultats détaillés du 28 décembre 2026. Les essais utilisent Windows 11, un i7-1165G7, 24 Gio de RAM, une MX350 de 2 Gio, Ollama 0.40.25, LiteLLM 1.115.0, PostgreSQL 17.12, OpenCode 2.6.3 et Claude Code 2.1.358. Les deux agents passent par `local-qwen-1.7b` sur `127.0.0.1:4000`.

## Identifier la couche en cause

| Symptôme | Observation et contrôle |
|---|---|
| Mémoire disponible faible | Les trois interruptions initiales de Claude Code coïncident avec la limite de 1,5 Gio. En phase 5 bis, la RAM est descendue à environ 1,1 Gio au premier chargement natif. La VRAM observée atteint 669 Mio au maximum. Aucun épuisement de VRAM n’a été observé. |
| Premier fragment tardif | Le premier chargement natif a pris 31,7 s sur 40,2 s. À chaud, l’appel d’outil a pris 1,475 s. Contrôler `ollama ps` et les durées natives avant d’attribuer un délai au proxy. |
| Contexte | La sonde à 2 048 tokens a dépassé 45 s. L’essai à 1 024 a abouti. Ollama a ensuite affiché 4 096 pour le proxy, 1,9 Go et 67 % CPU / 33 % GPU. À 1 024, la répartition était de 60 % CPU / 40 % GPU pour 1,6 Go. Ces pourcentages décrivent la répartition du modèle. |
| Réponse tronquée | Sur 13 appels historiques Claude Code, six ont atteint le plafond de 256 tokens de sortie. Le maximum observé était de 2 096 tokens d’entrée et 2 352 au total sur une requête. Aucun dépassement de la fenêtre de 4 096 n’est établi. Comparer les compteurs par requête aux limites. |
| HTTP 429 | Les cinq refus initiaux OpenCode ont persisté à 8 192 TPM. Des requêtes auxiliaires de titre étaient présentes. La concurrence avec une limite de un appel est plausible. Leur suppression a permis les cinq requêtes finales de scénario. En phase 5 bis, le refus Claude Code est intervenu après huit requêtes en moins d’une minute et environ 4 300 tokens. Le plafond de 8 RPM est l’hypothèse principale. Le statut seul ne précise pas le compteur. |
| HTTP 400 ou 499 | Trois refus initiaux Messages provenaient du filtre de format. La normalisation des blocs système et des champs auxiliaires a permis des flux 200. Un 499 a accompagné une annulation. Vérifier la route et les champs autorisés avant de relancer. |
| Appel absent | Le premier essai OpenCode a produit le nom et les arguments sous forme de texte. Seul un appel structuré déclenche le serveur. La consigne avec balises `<tool_call>` a permis l’exécution. La réponse finale incluait 37 avec du texte en plus. |
| Appel refusé | Les premières lectures, modifications et exécutions Claude Code ont atteint le serveur MCP puis été rejetées. Les anciens journaux indiquent seulement le refus. Demander explicitement `{}` ou le seul paramètre `code` a permis les reprises. Les nouveaux journaux indiquent la classe de l’erreur et le nombre de champs, sans valeurs. |
| Format de test refusé | Le vérificateur historique exigeait trois lignes `self.assertEqual` avec une syntaxe stricte. Un test de régression reproduit un rejet pour un espace supplémentaire. Le motif exact de l’échec historique reste inconnu. |

Les cinq scénarios retenus de phase 5 donnaient 2/5 pour OpenCode avec le 1.7B et 0/5 pour Claude Code avec le 4B. Les cinq délais Claude Code et les trois arrêts mémoire concernent des essais distincts. La phase 5 bis change le modèle de Claude Code, les consignes, le protocole de vérification et les quotas de test. Les taux décrivent deux campagnes différentes.

## Reproduire les contrôles

Utiliser PowerShell depuis la racine du projet, en compte standard, avec Ollama déjà actif. Vérifier que les services écoutent uniquement sur la boucle locale et qu’aucun autre modèle ni agent ne tourne. Prévoir une marge de RAM pour le chargement. Laisser chaque commande se terminer avant la suivante.

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory
ollama ps
nvidia-smi
.venv312\Scripts\python.exe scripts/postgresql.py start
.\scripts\Start-LiteLLM.ps1
Get-NetTCPConnection -LocalPort 4000,11434,5432 -State Listen | Select-Object LocalAddress,LocalPort
.venv312\Scripts\python.exe scripts/diagnose_agents.py iam
```

Le verrou partagé refuse les campagnes concurrentes. Le contrôle `/api/ps` refuse un autre modèle chargé. La protection interrompt à moins de 1 536 Mio libres et le lanceur exige 2 048 Mio avant chaque scénario agent. Le suivi échantillonne la RAM et la VRAM via `psutil` et `nvidia-smi`. Une valeur absente reste inconnue. Les pics dépendent de la fréquence de mesure.

```powershell
.venv312\Scripts\python.exe scripts/diagnose_agents.py native
ollama ps
.venv312\Scripts\python.exe scripts/diagnose_agents.py calibrate
.venv312\Scripts\python.exe scripts/diagnose_agents.py probe
ollama ps
```

La sonde native utilise `think=false`, 1 024 tokens de contexte, température 0, 96 tokens maximum et un délai socket de 45 s. Sans argument, elle ajoute la consigne système du premier essai. `calibrate` compare trois requêtes à un token de sortie. `probe` teste Chat Completions puis Messages, sans consigne système, avec le même plafond de sortie. Le contexte proxy est configuré à 4 096. Les flux sont vérifiés jusqu’au marqueur de fin.

Pour les agents, le plafond est de 256 tokens par réponse. Le modèle utilise `reasoning_effort: none` dans la configuration du proxy. Le lanceur ajoute `/no_think` et fixe `MAX_THINKING_TOKENS=0` pour Claude Code. Des marqueurs de raisonnement subsistent chez OpenCode. La température des agents dépend des clients. Les appels sont limités à un tour pour le texte, deux pour un outil et quatre pour la correction, avec 65 s par scénario et 90 s pour la correction.

```powershell
.venv312\Scripts\python.exe scripts/qualify_agents.py opencode text tool
.venv312\Scripts\python.exe scripts/qualify_agents.py opencode read create edit
.venv312\Scripts\python.exe scripts/qualify_agents.py opencode test
.venv312\Scripts\python.exe scripts/qualify_agents.py opencode repair
.venv312\Scripts\python.exe scripts/qualify_agents.py claude-code text tool
.venv312\Scripts\python.exe scripts/qualify_agents.py claude-code read create edit
.venv312\Scripts\python.exe scripts/qualify_agents.py claude-code test
.venv312\Scripts\python.exe scripts/qualify_agents.py claude-code repair
```

Chaque série reçoit une identité temporaire limitée au 1.7B, 8 RPM, 8 192 TPM, une requête simultanée et 30 minutes. La clé maître sert à la création et à la révocation. Les agents reçoivent uniquement leur clé virtuelle. Les deux routes ont renvoyé 401 sans clé et avec clé invalide, 403 pour le 4B, 200 avec autorisation et 401 après révocation. Les profils permanents restent à 6 RPM et 2 048 TPM pour OpenCode et à 2 RPM et 1 024 TPM pour Claude Code.

La campagne exploratoire a utilisé plusieurs formulations. Les [consignes versionnées](../../benchmarks/agents/phase5bis.json) contiennent les dernières adaptations. La troisième tentative de texte OpenCode a précédé l’arrêt mémoire. La dernière formulation de l’outil OpenCode reste à tester. Claude Code a réussi les premières formulations de texte et d’outil. Les séries sont désormais limitées à trois scénarios et la correction est isolée après le 429.

## Vérifier les preuves

Le serveur MCP local expose les seuls outils nécessaires au scénario. OpenCode utilise `fixture_…` et Claude Code `mcp__fixture__…`. Le serveur ne reçoit aucun chemin à choisir. Les outils de lecture, création, modification et test ciblent `sample.py` dans un espace neuf. Les règles de refus du shell, des écritures natives, des outils distants et de la recherche web restent actives. Voir les [serveurs MCP OpenCode](https://opencode.ai/docs/mcp-servers/), les [permissions OpenCode](https://opencode.ai/docs/permissions/) et la [configuration MCP Claude Code](https://code.claude.com/docs/en/mcp).

- Texte et outil exigent respectivement `OK` et `37` après retrait du raisonnement balisé. Un appel réel est obligatoire pour l’outil.
- Lecture exige un appel réussi et la restitution du mot aléatoire du fichier. Création et modification exigent une écriture et quatre assertions sur le fichier relu.
- Tests exige une exécution réelle de `unittest` sur 3, 0, −2 et 10. Le banc interprète uniquement les opérations arithmétiques autorisées sur l’arbre syntaxique.
- Correction exige un premier échec, une écriture puis une nouvelle exécution réussie. Le message d’échec indique le résultat attendu. Le banc vérifie de nouveau le fichier sans le modifier.

Le journal `.gateway/bis/<id>/calls.jsonl` contient les opérations. Les mesures du proxy sont dans `.gateway/agent-metrics.jsonl`. Les compteurs PostgreSQL sont rapprochés par alias temporaire et fenêtre d’exécution. Les profils isolés peuvent conserver les textes de test. Utiliser uniquement des données fictives.

Les connexions TCP observées des clients et descendants étaient locales. Claude Code a utilisé le port 4000. OpenCode a aussi utilisé des ports locaux éphémères. Aucune connexion externe ou directe aux ports 11434 et 5432 n’a été observée. Le proxy de sortie inactif, les profils vierges et les règles de fournisseurs limitent les replis. L’échantillonnage peut manquer des connexions brèves.

Après vérification des révocations, arrêter uniquement les services lancés pour les essais.

```powershell
ollama stop qwen3:1.7b
.\scripts\Stop-LiteLLM.ps1
.venv312\Scripts\python.exe scripts/postgresql.py stop
.venv312\Scripts\python.exe -m unittest discover -s tests -v
uv pip check --python .venv312\Scripts\python.exe
```

## Qualification sur la machine GPU de l’école

Relever d’abord la RAM, la VRAM, les versions et les modèles autorisés. Rejouer les sept scénarios avec le 1.7B et le même contexte de 4 096, en séparant démarrage à froid et répétitions à chaud. Conserver les protections et les clés temporaires. Vérifier la stabilité des résultats et les limites de sortie avant de tester le 4B s’il est déjà disponible et autorisé. Mesurer chaque changement de contexte séparément. Valider les outils sur des fichiers fictifs avant toute extension du périmètre.
