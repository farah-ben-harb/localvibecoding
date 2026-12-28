# Installer et utiliser le serveur MCP sous Windows

Utiliser PowerShell 7 à la racine du dépôt avec un compte standard. L’environnement `.venv312` du laboratoire fournit Python 3.12.10, LiteLLM et les dépendances des lanceurs. Le SDK officiel 2.3.0 accepte Python 3.10. La [liste des versions](../config/requirements-mcp.txt) fixe les dépendances directes. [Métadonnées du SDK](https://pypi.org/project/mcp/2.3.0/)

## Vérification sans réseau

Sur le poste validé, les dépendances étaient déjà présentes. Pour préparer un environnement dédié existant, vérifier les versions puis installer les dépendances manquantes si nécessaire. Les commandes ciblent uniquement `.venv312`.

```powershell
.venv312\Scripts\python.exe --version
uv pip install --python .venv312\Scripts\python.exe --only-binary :all: --require-hashes -r config/requirements-windows.lock
uv pip check --python .venv312\Scripts\python.exe
.venv312\Scripts\python.exe -m unittest discover -s tests -v
.venv312\Scripts\python.exe scripts/mcp_check.py
```

Le dernier contrôle lance le serveur par stdio, découvre les sept outils, lit une fiche et vérifie trois refus. Il ne nécessite aucun service d’inférence. Pour utiliser un autre client MCP, configurer l’exécutable Python de `.venv312` avec les arguments `-I -B`, le chemin absolu de `mcp_servers/server.py` et éventuellement `--tool` suivi du nom autorisé. Le processus attend les messages JSON-RPC sur son entrée standard.

## Accès GitHub

Après les tests simulés, vérifier les cinq lectures publiques. Consulter le [guide GitHub](mcp-github-integration.md) pour le mode privé facultatif et la révocation.

```powershell
.venv312\Scripts\python.exe scripts/mcp_check.py --github
```

## Essais avec les agents

Utiliser les clients OpenCode 2.6.3 et Claude Code 2.1.358 déjà configurés. Vérifier la RAM, l’absence d’autre agent, les modèles chargés et les interfaces d’écoute. Démarrer les services manquants si Ollama écoute déjà en local. Les commandes suivantes supposent PostgreSQL et LiteLLM arrêtés.

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory
ollama ps
.venv312\Scripts\python.exe scripts/postgresql.py start
.\scripts\Start-LiteLLM.ps1
Get-NetTCPConnection -LocalPort 4000,11434,5432 -State Listen | Select-Object LocalAddress,LocalPort
```

Attendre la fin de chaque commande avant la suivante. Vérifier les adresses `127.0.0.1` et le seuil de 2 048 Mio disponibles. Chaque invocation crée une clé temporaire et un profil neuf. Les règles MCP limitent les deux agents à un outil. La valeur de référence de 23 fichiers pour la PR #8 vient d’une vérification distincte et reste dans le vérificateur.

```powershell
.venv312\Scripts\python.exe scripts/mcp_agents.py opencode get_project_summary
.venv312\Scripts\python.exe scripts/mcp_agents.py claude-code get_project_summary
.venv312\Scripts\python.exe scripts/mcp_agents.py opencode read_project_documentation
.venv312\Scripts\python.exe scripts/mcp_agents.py claude-code read_project_documentation
.venv312\Scripts\python.exe scripts/mcp_agents.py opencode get_pull_request_details --expected-files 23
.venv312\Scripts\python.exe scripts/mcp_agents.py claude-code get_pull_request_details --expected-files 23
```

La mesure `integrated` exige une trace MCP réussie et la présence de la révision ou de la valeur attendue dans la réponse finale. Elle reste indéterminée pour les autres outils. Un essai sans appel peut recevoir HTTP 200. Examiner `exposed`, `calls` et `ok` avant de conclure.

Pour mesurer les tokens, utiliser le témoin sans outil et la calibration. Les résultats restent dans `.gateway/`. Les [limites de sécurité](mcp-security.md) s’appliquent aux deux clients.

```powershell
.venv312\Scripts\python.exe scripts/mcp_agents.py opencode read_project_documentation --baseline
.venv312\Scripts\python.exe scripts/mcp_agents.py claude-code read_project_documentation --baseline
.venv312\Scripts\python.exe scripts/mcp_tokens.py
```

En fin d’essai, vérifier les révocations et arrêter les services lancés pour la campagne. Décharger uniquement le modèle utilisé pour l’essai si aucun autre utilisateur ne l’utilise.

```powershell
ollama ps
ollama stop qwen3:1.7b
.\scripts\Stop-LiteLLM.ps1
.venv312\Scripts\python.exe scripts/postgresql.py stop
```

En cas d’arrêt brutal, contrôler les identités temporaires avant la reprise. Le [rapport de validation](phase7-validation.md) distingue les appels réels, les simulations et les refus attendus.
