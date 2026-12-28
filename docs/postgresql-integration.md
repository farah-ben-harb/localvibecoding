# PostgreSQL natif sous Windows

## Installation initiale

Utiliser PowerShell 7 et un compte Windows standard. Les prérequis sont Python 3.12 x64, uv, Node.js, Ollama et un volume D: NTFS. Le [README](../README.md) décrit le venv. Vérifier la disponibilité du port 5432 et l’absence du dossier cible. Le script installe les [binaires EDB distribués via PostgreSQL](https://www.postgresql.org/download/windows/) en version 17.12. Il vérifie l’empreinte de l’archive et réserve le dossier au compte courant, à SYSTEM et aux administrateurs.

```powershell
.\scripts\Install-PostgreSQL.ps1
.venv312\Scripts\python.exe scripts/postgresql.py init
.venv312\Scripts\python.exe scripts/postgresql.py migrate
.venv312\Scripts\python.exe scripts/postgresql.py check
```

`init` crée le cluster et le démarre. Le mot de passe de l’administrateur transite par un canal nommé local. Le script crée `litellm_app` et la base `litellm`. Les fichiers résident dans `D:\localvibecoding-lab` avec les sous-dossiers `pgsql`, `data` et `backups`. Le serveur utilise 128 Mio de mémoire partagée, 30 connexions au maximum et des sommes de contrôle.

Les deux règles HBA autorisent uniquement `lab_admin` sur `postgres` et `litellm_app` sur `litellm` depuis 127.0.0.1/32 avec [SCRAM-SHA-256](https://www.postgresql.org/docs/17/auth-password.html). Le rôle applicatif possède sa base pour permettre les migrations. Il peut modifier les objets de cette base. Les privilèges globaux de création de rôles et de bases, de réplication, de contournement RLS et de superutilisateur sont désactivés.

## Migrations

`migrate` génère le client Prisma 0.15.0 depuis le schéma de `litellm-proxy-extras` 0.4.128. Le script lance ensuite `python -m litellm.proxy.proxy_cli --skip_server_startup` avec `DATABASE_URL` en mémoire. La commande utilise le mécanisme officiel de [migration LiteLLM](https://docs.litellm.ai/docs/proxy/database_migrations) et vérifie le registre `_prisma_migrations`. Le premier passage nécessite les téléchargements Prisma depuis npm et le fournisseur des moteurs. Les caches du projet sont sous `.gateway/`.

Sous Windows, le watchdog de LiteLLM 1.115.0 appelle `os.kill(pid, 0)`. La [documentation Python](https://docs.python.org/3.10/library/os.html#os.kill) décrit le comportement de terminaison de Windows. Le proxy utilise `PRISMA_HEALTH_WATCHDOG_ENABLED=false` sur cette plateforme. Le contrôle initial de connexion reste actif. En cas de panne, vérifier la base et redémarrer le proxy. Réévaluer ce réglage à chaque mise à jour.

## Démarrage et arrêt

```powershell
.venv312\Scripts\python.exe scripts/postgresql.py start
.\scripts\Start-LiteLLM.ps1
.\scripts\Test-LiteLLM.ps1 --full
.\scripts\Stop-LiteLLM.ps1
.venv312\Scripts\python.exe scripts/postgresql.py stop
```

Le proxy exige Ollama actif. L’arrêt du serveur PostgreSQL attend les connexions restantes avec le mode `smart`. En cas de délai dépassé, vérifier les clients ouverts. Les deux services s’exécutent sous le compte utilisateur.

## Sauvegarde et récupération

```powershell
.venv312\Scripts\python.exe scripts/postgresql.py backup
```

Le script exécute `pg_dump -Fc` et lit le catalogue avec `pg_restore --list`. Conserver l’archive et une sauvegarde protégée des fichiers DPAPI séparément. La sauvegarde logique contient les données de la base, y compris les identifiants hachés et les métadonnées. Elle ne contient pas les rôles globaux. Le compte Windows et son profil DPAPI sont nécessaires pour déchiffrer les secrets existants.

Pour une récupération, arrêter le proxy et conserver le cluster d’origine. Préparer un cluster neuf isolé avec les mêmes rôles et une base vide via `init`, avant toute migration. Copier l’archive de confiance dans `backups`. Remplacer le nom d’exemple par celui de l’archive.

```powershell
.venv312\Scripts\python.exe scripts/postgresql.py restore litellm-AAAAMMJJ-HHMMSS.dump
.venv312\Scripts\python.exe scripts/postgresql.py check
.venv312\Scripts\python.exe scripts/postgresql.py usage
```

Le script refuse une base contenant des tables publiques. [pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html) utilise une transaction unique, avec arrêt sur erreur et restauration sous le propriétaire applicatif. Vérifier les clés et les compteurs avant remise en service. Si le profil DPAPI est perdu, recréer les identités et révoquer les anciennes. Une restauration peut réactiver des clés révoquées depuis la sauvegarde. Comparer les identités avant de rouvrir l’accès.
