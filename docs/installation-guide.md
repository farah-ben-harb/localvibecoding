# Installation Windows

Le laboratoire a été vérifié sur Windows 11 x64 avec 24 Gio de RAM, une MX350 de 2 Gio et un volume D: NTFS. Le profil de phase 10 utilise PowerShell 7.4 ou plus récent, Python 3.12.10 x64, uv, Git avec Git Bash, Node.js 24.18.0 et Ollama 0.40.25. Utiliser un compte standard et une copie du dépôt dans un dossier dédié.

## Préparer l’environnement

Depuis la racine du dépôt, contrôler `py -3.12 --version`, `uv --version`, `ollama list` et les ressources libres. Prévoir au moins 3 Gio de RAM disponible pour démarrer la pile. L’installation de la supervision demande 5 Gio libres sur D: en plus de la place nécessaire aux autres composants.

```powershell
uv venv --python 3.12.10 --no-python-downloads .venv312
uv pip install --python .venv312\Scripts\python.exe --only-binary :all: --require-hashes -r config/requirements-windows.lock
uv pip check --python .venv312\Scripts\python.exe
.venv312\Scripts\python.exe -m unittest discover -s tests
```

Le [fichier verrouillé](../config/requirements-windows.lock) fixe 151 paquets avec leurs empreintes. Le profil historique `.venv` sous Python 3.10 comporte des dépendances vulnérables. Les scripts PowerShell utilisent `.venv312`. Préserver l’ancien environnement pour comparer les résultats historiques.

## Préparer les services

1. Vérifier la présence de `qwen3:1.7b` et `qwen3:4b`. L’installation et les contrôles ne téléchargent pas de modèle. Le profil de démarrage vérifie les deux alias. Si Ollama est déjà actif, confirmer son écoute sur `127.0.0.1:11434`.
2. Pour une première installation, suivre le [guide PostgreSQL](postgresql-integration.md). Le script vérifie l’archive EDB, prépare le dossier protégé sur D: et crée le cluster 17.12. Exécuter `init` et `migrate` uniquement sur le nouveau cluster.
3. Pour un cluster existant, générer le client Prisma dans le nouvel environnement sans rejouer les migrations. Le script réutilise le cache du projet et le secret DPAPI du compte courant.

```powershell
.venv312\Scripts\python.exe scripts\postgresql.py generate
```

4. Installer la supervision avec le [guide Windows](monitoring-installation.md). Prometheus 3.17.0 et Grafana OSS 13.4.1 sont installés sur D: avec contrôle SHA-256. Le mode léger fonctionne sans ces deux exécutables.
5. Préparer [OpenCode 2.6.3](agents/opencode.md) et [Claude Code 2.1.358](agents/claude-code.md). Vérifier que les lanceurs trouvent les binaires prévus par `scripts/agents.py`. Le serveur MCP est fourni par le SDK Python 2.3.0.

## Premier accès

Arrêter le cluster après sa préparation s’il a été lancé par `init`. Le script de pile refuse de reprendre un cluster ou une passerelle déjà actifs. Démarrer avec `Start-Stack.ps1`. Le premier lancement de LiteLLM crée sa clé maître et son sel sous DPAPI. Pour les profils permanents absents uniquement, créer les identités selon le [guide IAM](iam-and-virtual-keys.md). Les contrôles d’agents de phase 10 créent leurs propres clés temporaires.

```powershell
.\scripts\Start-Stack.ps1
.\scripts\Test-Stack.ps1
```

Le [guide d’utilisation](user-guide.md) détaille les options. Les scripts ne lancent aucun service en arrière-plan au démarrage de Windows. Les secrets DPAPI dépendent du compte et de la machine. Une copie du dépôt seule ne transfère pas les accès.
