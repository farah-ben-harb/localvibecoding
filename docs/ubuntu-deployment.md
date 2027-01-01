# Installation Ubuntu et exploitation

Profil à préparer avec l'équipe informatique. Les scripts sont destinés à un
hôte dédié. La recette Actions couvre les stockages et les contrôles de profil.
L'activation systemd, le GPU et les règles réseau de l'école restent à qualifier.

## Préparation en lecture seule

Réserver Ubuntu 24.04 x86-64, Python 3.12.10, PostgreSQL 16, Node, Redis avec
TLS, Nginx et systemd. Vérifier la disponibilité de 4 Gio de RAM au minimum,
les ports, le stockage chiffré, le pilote NVIDIA et les droits des comptes.
Évaluer séparément la taille des poids, le cache KV et la mémoire restante.
Consigner les versions, empreintes et autorisations. Conserver un répertoire
de version propriétaire root, sans écriture par les services, sous
`/opt/localvibe/releases`. Réserver les données sous `/var/lib/localvibe`.

Avec un inventaire de l'hôte et une version vérifiée de LLMFit, comparer les
candidats avec `llmfit recommend --json` hors réseau. Consigner le modèle,
la licence, la quantification, les GPU et le contexte retenus. Le profil cible
accepte un seul alias Qwen à la fois. Vérifier localement les poids safetensors
et leurs empreintes. L'exemple est limité à la boucle locale. Le choix du
modèle et la validation de la compatibilité CUDA restent à faire sur place.

Valider un environnement vLLM séparé sous `/opt/localvibe/engine` avec un verrou
de roues et de hachages adapté au pilote. Vérifier les options de `vllm serve`,
le support des outils et les métriques avant ouverture. Le moteur fonctionne
hors ligne avec un jeton distinct. Interdire la sortie Internet et les accès
directs depuis les postes étudiants. Seul le worker doit joindre le moteur.

## Installation des dépendances et génération

Depuis la racine d'une version approuvée, avec un dépôt de roues local privé,
préparer un environnement vierge. Le verrou Linux reprend les empreintes du
verrou Windows en retirant seulement pywin32. Les installations sont limitées
aux roues vérifiées et suivies de pip check. Préparer séparément les binaires
Prisma vérifiés sous `.venv/prisma/node_modules/prisma` et le client généré pour
le schéma LiteLLM. L'installation initiale ne configure aucun service.

```bash
python3.12 -m scripts.ubuntu install --venv "$PWD/.venv" --wheelhouse /srv/localvibe/wheels
.venv/bin/python -m scripts.ubuntu diagnostic --profile /etc/localvibe/profile.json
.venv/bin/python -m scripts.ubuntu prepare --profile /etc/localvibe/profile.json --output "$PWD/staged"
```

Le diagnostic ne crée aucun fichier. La préparation refuse de remplacer un
fichier différent. Reprendre [le profil exemple](../deploy/ubuntu/profile.example.json)
avec deux DNS, l'IPv4 de service et le réseau de gestion validés. Vérifier la
correspondance de l'alias et des poids. Activer OIDC avec les cinq champs de
[l'autorité approuvée](portal-oidc.md). Un profil sans OIDC reste réservé aux
essais locaux. Le profil partagé exige une autorité validée.

## Installation contrôlée par l'administrateur

1. Créer les comptes système sans connexion interactive `lvpg`, `lvredis`,
   `lvworker`, `lvengine`, `lvadmin`, `lvportal`, `lvagents`, `lvnginx` et
   `lvmonitor` avec groupes distincts. Restreindre l'accès GPU à lvengine.
   Préparer les répertoires d'état et de travail privés par compte. Vérifier
   les règles de filtrage dès le démarrage, y compris IPv6 et l'accès local
   des comptes étudiants. La [recette HTTPS](portal-https.md) est le modèle
   de contrôle. Interdire l'accès des étudiants aux services internes.
2. Préparer `/etc/localvibe/credentials` en 0700 root. Installer des fichiers
   en 0600 via le gestionnaire de secrets. Employer des valeurs distinctes,
   aléatoires de 32 à 512 caractères compatibles URL, avec préfixe sk- pour
   master. Prévoir master, salt, database, channel, service, marker,
   redis-password, engine-token et oidc-secret. Utiliser uniquement des
   certificats approuvés pour portal, agents et public-ca. Préparer une
   paire interne loopback avec SAN IP 127.0.0.1 et DNS portal.internal et
   une paire Redis avec SAN IP 127.0.0.1 et sa CA redis-ca. Les fichiers
   portent les suffixes .crt et .key. Séparer la CA des clés privées.
3. Vérifier les fichiers générés. Installer les trois configurations dans
   `/etc/localvibe` et les unités et la cible dans `/etc/systemd/system`.
   Utiliser `systemd-analyze verify` puis `systemctl daemon-reload`. Contrôler
   la configuration Nginx avec ses credentials dans un contexte privé.
   Les unités chargent les secrets par service, avec journalisation limitée
   aux événements agrégés du relais. Ne pas transmettre de secrets via argv.
4. Exécuter les opérations ponctuelles via une unité transitoire protégée
   avec `systemd-run --wait --collect`, le compte indiqué, le répertoire
   de version, `UMask=0077` et les seuls `LoadCredential` nécessaires.
   Lancer `.venv/bin/python -m scripts.ubuntu_ops` suivi de l'action.
   Préparer le répertoire d'état de lvpg et lancer init-pg sous lvpg.
   Démarrer lv-pg, vérifier la disponibilité et lancer create-pg avec
   database sous lvpg. Exécuter migrate sous lvworker avec database.
   Contrôler le registre de migrations. Démarrer lv-redis, puis lancer
   first-admission sous lvredis avec redis-ca.crt, redis-password et marker
   uniquement à l'initialisation d'un volume vierge.
5. Avec les credentials de lvportal, exécuter `python -m scripts.ubuntu_service provision`
   sous lvportal. Fournir le sujet administrateur par entrée standard privée
   sans écho ni historique. Lier ensuite chaque étudiant créé par l'administrateur
   avec la même commande suivie de son identifiant local. Arrêter le portail
   avant une opération d'association. Garder la correspondance hors Git.
6. Démarrer lv-engine, vérifier sa disponibilité, démarrer lv-worker puis
   lv-admin, lv-portal, lv-agents, lv-nginx et lv-monitor. Vérifier les
   services avant de tester le flux utilisateur. L'action health sous
   lvmonitor demande les mêmes credentials que son unité. Vérifier la chaîne
   TLS et les refus depuis les postes étudiants. Installer la supervision
   [Prometheus et Grafana](portal-observability.md). Activer localvibe.target
   au démarrage après approbation. Après un redémarrage Redis, la reprise des
   admissions requiert un contrôle manuel.

## Sauvegarde, restauration et retour arrière

Fermer l'entrée, révoquer les clés temporaires, attendre les réponses et
la vidange des écritures. Relever le nombre d'entrées Redis au repos et
contrôler le dernier état AOF. Arrêter les unités de la cible, puis démarrer
seulement lv-pg. Sur un volume chiffré privé, lancer backup avec
`--archive /chemin/prive/nouvelle-sauvegarde`, dans un contexte d'administration
avec database. Conserver le manifeste SHA-256 et une copie de confiance hors
du volume. Le jeu inclut pg_dump, les segments AOF et SQLite. Réserver les
secrets, certificats et clés de chiffrement dans le coffre séparé.

Pour restaurer, employer un volume neuf et un cluster dédié avec base portal
vide et rôle créé. Valider le manifeste contre sa copie de confiance. Lancer
restore avec la même option d'archive. Vérifier les propriétaires et modes,
dont lvredis pour l'AOF et lvportal pour SQLite. Préserver le fichier
`redis/initialized` du volume d'origine sous contrôle administratif. En cas
d'échec, isoler la destination incomplète. Contrôler les sessions et révoquer
les clés susceptibles de réapparaître avant toute ouverture.

Après un redémarrage Redis, vérifier l'intégrité de l'AOF, les marqueurs,
les compteurs observés, l'absence d'erreurs ACL et les expirations normales.
La reprise exige un nombre d'entrées vérifié indépendamment. Sous lvredis,
utiliser les mêmes credentials que first-admission et `resume --expected-entries N`.
Si l'état attendu est inconnu, garder l'entrée fermée et examiner l'incident.
Tester un refus 429 et vérifier la concordance des statistiques avant reprise.

Pour une mise à jour, préparer la version suivante dans un dossier distinct.
Sauvegarder et valider sur une copie isolée. Vérifier la compatibilité du
schéma et des secrets. En cas d'échec, arrêter la cible, réinstaller les unités
et configurations précédentes, restaurer sur un volume neuf si le schéma a
changé, puis vérifier les admissions et les sessions. Conserver les preuves
expurgées. Nettoyer uniquement les répertoires temporaires inventoriés de
la version abandonnée après contrôle des processus et des écoutes.

[LLMFit](https://github.com/AlexsJones/llmfit) · [Options vLLM](https://docs.vllm.ai/en/latest/cli/serve/) · [pg_dump](https://www.postgresql.org/docs/16/app-pgdump.html)
