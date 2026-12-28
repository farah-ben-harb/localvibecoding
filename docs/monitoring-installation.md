# Installation et utilisation sous Windows 11

Utiliser PowerShell 7 depuis la racine du dépôt, avec le compte Windows du laboratoire. Le [guide PostgreSQL](postgresql-integration.md) prépare le répertoire protégé `D:\localvibecoding-lab` et la base. Prévoir la configuration LiteLLM, Ollama et l’environnement Python 3.12 x64 du projet.

## Première installation

Le script refuse un répertoire de supervision existant, un port occupé, moins de 5 Gio libres sur D: ou moins de 2 Gio de RAM disponible. Il télécharge les archives officielles par HTTPS puis vérifie leurs empreintes SHA-256 avant extraction. Les archives, binaires et données restent sous `D:\localvibecoding-lab\monitoring`. Aucune élévation ni service Windows.

```powershell
.\scripts\Install-Monitoring.ps1
uv pip install --python .venv312\Scripts\python.exe --only-binary :all: --require-hashes -r config/requirements-windows.lock
uv pip check --python .venv312\Scripts\python.exe
```

Versions et empreintes épinglées dans le [script](../scripts/Install-Monitoring.ps1). Prometheus 3.17.0 et Grafana OSS 13.4.1 sont les distributions Windows amd64. La dépendance `prometheus-client==0.20.0` est partagée avec LiteLLM. Les autres dépendances directes sont `httpx==0.29.0`, `psutil==7.2.2` et `pywin32==312`.

[Prometheus](https://prometheus.io/download/) · [Grafana OSS](https://grafana.com/grafana/download/13.4.1?edition=oss&platform=windows) · [Installation Grafana sous Windows](https://grafana.com/docs/grafana/latest/setup-grafana/installation/windows/)

## Démarrer et vérifier

Si les services du laboratoire sont arrêtés, lancer PostgreSQL puis LiteLLM avec Ollama déjà actif. Redémarrer LiteLLM après une modification de sa configuration. Le premier lancement de Grafana peut prendre plus d’une minute pour initialiser SQLite.

```powershell
.venv312\Scripts\python.exe scripts\postgresql.py start
.\scripts\Start-LiteLLM.ps1
.\scripts\Start-Monitoring.ps1
.\scripts\Test-Monitoring.ps1
```

Le contrôle attend la première collecte, vérifie les cibles, les règles, les accès et les requêtes des tableaux. Ajouter `-Seconds 60` pour mesurer la mémoire résidente et le CPU des processus de supervision. Les sondes suivantes sont facultatives. La première crée puis révoque une clé temporaire et lance une seule inférence. La seconde invoque le serveur MCP en stdio sur des données locales. Attendre une collecte avant de relire les séries.

```powershell
.venv312\Scripts\python.exe scripts\probe_metrics.py
.venv312\Scripts\python.exe scripts\mcp_check.py
.\scripts\Test-Monitoring.ps1
```

## Accéder aux tableaux de bord

Le superviseur crée un mot de passe aléatoire et une clé de chiffrement Grafana sous DPAPI. Pour utiliser le navigateur, choisir un mot de passe personnel dans un terminal interactif avec la commande ci-dessous. La saisie est masquée. Le script actualise la copie DPAPI après vérification de la nouvelle connexion. En cas d’interruption, conserver les deux copies chiffrées et vérifier l’accès avant de recommencer.

```powershell
.venv312\Scripts\python.exe scripts\grafana_password.py
```

Se connecter avec le compte `admin` sur [Grafana](http://127.0.0.1:3000/). Ouvrir [LLM Gateway](http://127.0.0.1:3000/d/lab-gateway), [Infrastructure](http://127.0.0.1:3000/d/lab-infra) ou [Agents et MCP](http://127.0.0.1:3000/d/lab-mcp). La source et les tableaux sont provisionnés depuis `monitoring/grafana/`. Modifier les JSON versionnés pour conserver les changements.

## Arrêter et redémarrer

```powershell
.\scripts\Stop-Monitoring.ps1
.\scripts\Stop-LiteLLM.ps1
.venv312\Scripts\python.exe scripts\postgresql.py stop
```

La première commande suffit pour arrêter la supervision seule. Elle vérifie le superviseur du projet et demande l’arrêt de ses processus enfants. Les deux autres commandes arrêtent la passerelle et la base. Pour redémarrer, reprendre les commandes de démarrage. Si un marqueur subsiste après une interruption, contrôler le PID, la ligne de commande et les ports avant toute intervention. Conserver les données de `tsdb`, `grafana-data` et les fichiers DPAPI associés.
