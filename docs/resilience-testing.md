# Tests de résilience

Réserver le laboratoire à ces essais. Démarrer PostgreSQL, LiteLLM et la supervision selon le [guide](monitoring-installation.md). Contrôler les ports, les ressources et l’absence de clients actifs. Ne lancer qu’un exercice à la fois. Les commandes suivantes interrompent réellement des services locaux.

```powershell
.venv312\Scripts\python.exe scripts\resilience.py postgres
.venv312\Scripts\python.exe scripts\resilience.py gateway
.venv312\Scripts\python.exe scripts\resilience.py monitoring
ollama ps
.venv312\Scripts\python.exe scripts\resilience.py ollama
```

## PostgreSQL et Prisma

Le script refuse l’arrêt si la base présente une autre activité ou des sessions étrangères au compte applicatif. Il demande un arrêt rapide par `pg_ctl` sur le cluster du laboratoire. Le proxy reste actif. La sonde vérifie la vivacité, une clé virtuelle déjà utilisée et le PID de `query-engine-windows.exe`. La base redémarre dans le bloc de nettoyage, même si l’attente de l’alerte échoue.

Observer `LabServiceDown` dans [Prometheus](http://127.0.0.1:9090/alerts). Le temps de détection inclut le délai de collecte et la minute de maintien. Après reprise, vérifier les migrations, le compte limité, le retour de la clé et la résolution de l’alerte. La vivacité HTTP et une clé en cache ne prouvent pas que la base est accessible. La révocation après reprise vérifie une opération d’écriture.

Le redémarrage de LiteLLM vérifie la conservation d’une clé de test et le renouvellement du processus Prisma. Le contournement Windows du watchdog reste en place. Le redémarrage de la supervision vérifie ensuite les cibles, les règles, Grafana et ses panneaux après la première évaluation.

## Ollama

Décharger le modèle de test avant cet exercice. Prévoir au moins 4 Gio disponibles et le port 11435 libre. L’instance de test utilise les poids existants sur `127.0.0.1:11435`. Le script arrête temporairement LiteLLM, lance une copie de la configuration pointant sur ce port et vérifie l’appartenance du processus. Il contrôle le chat avant l’arrêt, pendant la panne et après redémarrage. L’instance habituelle sur 11434 reste disponible. La supervision continue de mesurer le port habituel.

La restauration de la passerelle standard et la révocation de la clé sont prévues en sortie. En cas d’interruption, vérifier le marqueur local, les ports et les clés temporaires avant de relancer. Le délai de récupération applicative inclut le redémarrage du serveur et l’inférence à froid.

## Restauration isolée

Arrêter LiteLLM et laisser PostgreSQL actif. Prévoir 3 Gio de RAM libre, 5 Gio sur D: et le port 55432 libre.

```powershell
.\scripts\Stop-LiteLLM.ps1
.venv312\Scripts\python.exe scripts\restore_drill.py
.venv312\Scripts\python.exe scripts\postgresql.py check
```

Le script prélève un instantané cohérent en lecture seule de la base `litellm` sur 5432. Il crée un cluster éphémère sous le répertoire protégé du laboratoire, avec mot de passe aléatoire, SCRAM et écoute locale sur 55432. Il contrôle l’identité de la cible et l’absence de tables dans la base `recovery`. La restauration est atomique, sans reprise des propriétaires ou privilèges. Le script compare le nombre de lignes de chaque table avec la source, contrôle à nouveau celle-ci, arrête le cluster temporaire et nettoie ses propres fichiers.

L’exercice valide le transfert des données et la cohérence des comptages. Il ne valide pas les rôles, les permissions applicatives ou une remise en production. En cas d’échec, conserver les fichiers protégés du test pour diagnostic et contrôler le port avant toute intervention. [Options de pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html)

Les [temps observés](phase9-validation.md) sont propres à ce poste.
