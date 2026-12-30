# Machine 5 · Guide de qualification des agents

**Guide générique · LocalVibeCoding AI · Qualification Linux sur une machine à deux GPU**

Ce document décrit une procédure. Il ne contient aucun relevé de site. Les chemins, les ports, les noms et les budgets sont des exemples à adapter dans un espace privé. Les valeurs d’accès réelles restent hors Git.

Objectif : comparer Claude Code CLI et OpenCode sur les mêmes tâches, avec le même modèle local. L’inventaire détermine le nombre de GPU utilisables, leur mémoire, les versions et les modèles disponibles. Ce guide suppose Ubuntu, Bash, un compte dédié et des logiciels déjà disponibles. Les commandes sont à lire et à exécuter **bloc par bloc**. Les valeurs en majuscules dans les exemples désignent des paramètres à renseigner. Utiliser uniquement les valeurs communiquées par les encadrants.

| Étape | Accord requis | Livrable |
| --- | --- | --- |
| A · Inventaire | Accès SSH et périmètre de lecture accordés | Fiche anonymisée des ressources, ports et candidats |
| B · Préparation | Réservation des GPU, compte, espace privé, namespace, services de test et base dédiée | Environnement isolé, tests hors ligne, contrôles IAM |
| C · Pilote | Autorisation explicite de charger le modèle et de lancer des inférences | Deux paires d’essais MCP, décision de poursuite |
| D · Benchmark | Accord sur le pilote, le modèle, le budget et le créneau | 48 essais par configuration et bilan comparatif |
| E · Clôture | Procédure de nettoyage convenue avant démarrage | Révocations, arrêt des seules instances réservées et restitution |

Avant le déplacement, obtenir les paramètres SSH, l’empreinte SHA-256 de la clé hôte, les répertoires autorisés, les GPU réservés et la durée du créneau. Confirmer le contact d’urgence, les règles d’export, le mode d’accès aux secrets et le responsable du nettoyage. Faire confirmer les limites de RAM, VRAM, température et puissance. Réserver du temps pour arrêter la pile avant la fin du créneau.

Limiter les opérations aux composants de test déjà disponibles. Exclure les téléchargements, les installations globales, les changements de pilote, les ports externes, les tunnels SSH et toute modification des services ou bases de production. Utiliser uniquement les identités dédiées au créneau. Garder les sorties brutes sur le serveur. Les commandes de la partie A s’arrêtent avant toute création de ressource.

## Checklist de terrain et de recette

Cocher chaque point après vérification. Pour un point bloqué, noter le motif et la décision dans le compte rendu privé. Une case cochée ne vaut pas autorisation. Garder les preuves brutes dans l’espace réservé et partager uniquement les mesures expurgées.

### Prérequis et autorisations

- [ ] Confirmer l’identité de l’hôte par son empreinte SSH, le compte dédié et le périmètre de lecture.
- [ ] Obtenir les répertoires autorisés, les versions des outils, les poids locaux approuvés et le moyen de recevoir les secrets.
- [ ] Faire valider séparément la préparation, les opérations privilégiées, le chargement du modèle, le pilote, la campagne et le nettoyage.
- [ ] Réserver les GPU et le créneau, fixer les limites de RAM, VRAM, température et puissance, puis prévoir le temps de restitution.
- [ ] Désigner les responsables de l’arrêt, du traitement des incidents et de la validation des exports.

### Diagnostic en lecture seule · A

- [ ] Vérifier le système et le CPU avec `uname -srmo`, `lscpu` et `nproc`.
- [ ] Relever la mémoire disponible, les quotas et le stockage avec `free -h`, `df -hT`, `df -i` et `quota -s`.
- [ ] Inventorier les GPU, leurs mémoires, la topologie et les pilotes avec `nvidia-smi`, `nvidia-smi topo -m` et, si disponible, `nvcc --version`.
- [ ] Examiner les écoutes et services avec `ss -H -lntup` et `systemctl list-units`. Confirmer la disponibilité des ports avec l’équipe.
- [ ] Identifier les révisions locales et leurs formats. Remettre une fiche sans noms de comptes, chemins, adresses ni identifiants matériels.

### Préparation et déploiement autorisés · B et C

- [ ] Vérifier le namespace dédié avec `ip -br address`. Seule la boucle locale doit être active. Confirmer l’isolation des fichiers et des clients.
- [ ] Vérifier la révision Git, les dépendances, les binaires et les empreintes des fixtures. Exécuter les tests hors ligne.
- [ ] Croiser LLMFit avec la VRAM disponible par carte, les poids réels et la compatibilité vLLM. Consigner le choix du modèle, du format, du parallélisme et du parseur.
- [ ] Vérifier le plan hors ligne, les ports distincts et la configuration privée de LiteLLM. Confirmer que la base de test est isolée.
- [ ] Après accord de chargement, contrôler les écoutes, la santé du moteur, l’alias unique, le contexte de 4 096 tokens et les métriques.
- [ ] Vérifier les refus sans clé et avec clé fictive. Confirmer la désactivation de la télémétrie, de la journalisation des conversations et des fournisseurs externes.

### Pilote et benchmark · C et D

- [ ] Exécuter les deux paires du pilote avec ordre inversé, après redémarrage du seul moteur de test entre les paires.
- [ ] Vérifier les quatre verdicts MCP, les appels structurés, les retours d’outil et la révocation des clés. Consigner tout blocage.
- [ ] Obtenir l’accord de poursuite. Lancer une configuration à la fois, en distinguant le préchauffage des 48 essais mesurés.
- [ ] Surveiller les ressources et les erreurs. Conserver les échecs et les interruptions. Suspendre aux seuils convenus.
- [ ] Vérifier la cohérence CSV/JSON, l’ordre des essais et les effectifs par agent. Séparer chaque configuration et les résultats du pilote.

### Recette et restitution · D et E

- [ ] Confirmer les 24 essais par agent et les trois répétitions par scénario, ou indiquer « série partielle » avec les effectifs réels.
- [ ] Vérifier les verdicts indépendants, les refus attendus, les temps de réponse et les compteurs d’usage. Signaler les données absentes.
- [ ] Comparer les résultats à paramètres constants et documenter les exceptions. Faire approuver les conclusions par l’équipe.
- [ ] Confirmer la révocation de toutes les clés, l’arrêt des seules instances de test, la restitution des GPU et le nettoyage autorisé.
- [ ] Contrôler les artefacts avant partage. Exclure les secrets, les sorties brutes, les identifiants, les informations personnelles et les adresses internes.
- [ ] Consigner le statut final parmi « validé », « incomplet » et « bloqué », avec les réserves et les actions restantes.

La recette est complète lorsque les conditions d’accès, les deux protocoles, les résultats et le retour à l’état initial sont vérifiés. Une série complète peut contenir des échecs. Le taux de réussite des agents reste une mesure distincte de la validité du protocole.

## A · Diagnostic en lecture seule

### A1 · Connexion depuis PowerShell

Remplacer les exemples. Vérifier l’empreinte sur un canal indépendant auprès de l’encadrant avant d’accepter la clé à la première connexion. En cas de changement, interrompre la connexion et demander confirmation. Utiliser l’identité SSH déjà approuvée. La première connexion peut enregistrer la clé hôte sur le PC.

```powershell
$Machine = 'HOTE_AUTORISE'
$Compte = 'COMPTE_AUTORISE'
$Port = 22
ssh -o ForwardAgent=no -o ForwardX11=no -o ClearAllForwardings=yes -o StrictHostKeyChecking=ask -p $Port "$Compte@$Machine"
```

Si un bastion est imposé, ajouter `-J COMPTE_BASTION@HOTE_BASTION:PORT_BASTION` à la commande et vérifier aussi sa clé. Ne pas copier de clé privée sur la machine. Une fois connecté, confirmer que le nom de l’hôte correspond à la machine réservée.

### A2 · CPU, mémoire et espace de travail

Exécuter sur Ubuntu, sans `sudo`. Remplacer le répertoire par le chemin approuvé. Si une commande manque, indiquer « indisponible » et demander à l’encadrant.

```bash
date -u +%FT%TZ
hostname -s
id -u
uname -srmo
cat /etc/os-release
lscpu
nproc
free -h
grep -E '^(MemTotal|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo
cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/cpu.max
df -hT -- "$PWD"
df -i -- "$PWD"
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
quota -s
```

Relever CPU logique et physique, RAM disponible, swap, limites du compte, espace réellement disponible et inodes. Pour un quota de groupe ou un cgroup imbriqué, demander la limite effective. Le lanceur mesure la RAM hôte via psutil. Une limite plus basse du compte impose une surveillance complémentaire.

### A3 · GPU, VRAM, pilotes et CUDA

```bash
nvidia-smi
nvidia-smi -L
nvidia-smi --query-gpu=index,name,uuid,driver_version,memory.total,memory.used,memory.free,utilization.gpu,temperature.gpu,power.draw --format=csv
nvidia-smi --query-gpu=index,compute_cap --format=csv
nvidia-smi topo -m
nvidia-smi --query-compute-apps=gpu_uuid,used_memory --format=csv
command -v nvcc && nvcc --version
cat /proc/driver/nvidia/version
```

Relever la VRAM **par carte** en Mio, les indices physiques et la topologie. Garder les UUID en interne. Si MIG, ordonnanceur ou remappage CUDA, demander la correspondance exacte avant toute utilisation. Toute activité inattendue sur une carte réservée suspend la qualification. La version CUDA affichée par `nvidia-smi` indique la compatibilité du pilote. `nvcc` décrit le toolkit installé, qui peut être absent. La version CUDA de PyTorch sera relevée dans l’environnement de test. [NVIDIA, référence nvidia-smi](https://docs.nvidia.com/deploy/nvidia-smi/index.html)

### A4 · Services, ports et versions

Contrôler les écoutes localement. Éviter les listes d’arguments de processus, les exports d’environnement et les journaux bruts qui peuvent contenir des secrets. Ne pas sonder les API des services existants.

```bash
ss -H -lntup
ss -H -lnt '( sport = :4000 or sport = :8000 or sport = :4300 or sport = :8300 or sport = :5432 or sport = :55432 )'
systemctl list-units --type=service --state=running --no-pager --plain | grep -Ei 'ollama|vllm|litellm|postgres|grafana|prometheus|portal'
systemctl --user list-units --type=service --state=running --no-pager --plain
ip netns list
for exe in python3 git nvidia-smi llmfit vllm litellm claude opencode psql; do
  command -v "$exe" || printf 'Absent : %s\n' "$exe"
done
```

Noter l’adresse d’écoute, le port, le propriétaire confirmé et le namespace. Les processus d’autres comptes peuvent être masqués. Demander à l’équipe de confirmer l’inventaire. Les ports 4300, 8300 et 55432 sont des exemples à réserver, le relais utilisera un port éphémère. Le namespace de test aura sa propre boucle locale.

### A5 · Candidats installés et préfiltrage mémoire

Demander un répertoire de modèles approuvé et sa liste de révisions. Limiter l’inventaire à cette racine. Lire les métadonnées JSON sans charger les poids ni importer de code du modèle. Choisir le chemin de la révision après inspection de la liste.

```bash
MODELS=/CHEMIN_AUTORISE/MODELES
find "$MODELS" -maxdepth 3 -type f -name config.json -print
MODEL_DIR="$MODELS/REVISION_AUTORISEE"
du -sh -- "$MODEL_DIR"
python3 -I -B - "$MODEL_DIR" <<'PY'
import json, pathlib, sys
d = pathlib.Path(sys.argv[1])
c = json.loads((d / "config.json").read_text())
for name in ("model_type", "architectures", "torch_dtype", "dtype", "max_position_embeddings",
             "num_hidden_layers", "num_attention_heads", "num_key_value_heads", "head_dim"):
    print(name, c.get(name))
q = c.get("quantization_config") or {}
print("quantification", q.get("quant_method"), "bits", q.get("bits"))
print("poids safetensors, Gio", round(sum(f.stat().st_size for f in d.glob("*.safetensors")) / 2**30, 2))
print("gabarit séparé", (d / "chat_template.jinja").is_file())
PY
```

Vérifier auprès de l’équipe la résolution des liens, la présence de tous les fragments, du tokenizer, du gabarit d’outils et la provenance des poids. Une taille nulle pour les fichiers safetensors signifie que le format reste à identifier. Écarter les révisions qui exigent un accès externe ou l’exécution de code distant.

| Candidat si présent | Ordre de qualification | Calcul indicatif des poids seuls |
| --- | --- | --- |
| Qwen3 1.7B ou équivalent | Référence sur vLLM, TP=1 | Environ 3,2 Gio en 16 bits |
| Qwen3 8B | TP=1 si le budget le permet | Environ 14,9 Gio en 16 bits |
| Qwen3 14B | TP=2 en 16 bits ou révision quantifiée en TP=1 | Environ 26,1 Gio en 16 bits, 6,5 Gio théoriques à 4 bits |
| Qwen3-Coder-30B-A3B-Instruct | Vérifier une révision quantifiée compatible et les deux cartes | Environ 55,9 Gio en 16 bits pour 30 milliards de paramètres, 14 Gio théoriques à 4 bits |

Ces chiffres sont des estimations, sans métadonnées de quantification, buffers, CUDA, cache KV ni surcoût de communication. Un modèle MoE conserve les poids de ses experts même si seuls certains sont actifs. La mémoire de deux cartes ne constitue pas un espace continu. En TP=2, vérifier la charge sur **chaque** carte et la divisibilité des têtes d’attention. Pour une attention classique, estimer le cache KV brut d’une séquence avec `2 × couches × têtes KV × dimension de tête × tokens × octets par élément`. La répartition et la réservation réelle dépendent du moteur. Exemple de décision : si la carte offre 20 Gio, le budget initial de 80 % représente 16 Gio. Des poids estimés à 14,9 Gio ne laissent qu’environ 1,1 Gio pour le reste. Écarter cette configuration si les marges sont insuffisantes.

**Point d’arrêt A.** Présenter aux encadrants la fiche d’inventaire, les modèles présents, l’espace libre, les conflits éventuels et les réservations demandées. Sans accord pour la préparation, quitter avec `exit`. Ne pas lancer LLMFit sur l’hôte partagé si sa version peut écrire un cache ou contacter un catalogue.

## B · Préparation soumise à autorisation

**Accord écrit avant cette partie.** Valider le compte de campagne, la durée, la liste des modèles, l’isolement, les droits de lecture des poids, les ports, la base vierge et le plan de retrait. L’activation de vLLM est reportée à C car elle charge les poids et peut effectuer des opérations de profilage GPU.

### B1 · Créer un namespace dédié avec l’encadrant

L’encadrant choisit un nom unique et un compte de test sans privilèges. Le compte doit être distinct des services existants. Demander à l’équipe de limiter l’accès des processus clients au seul relais avec les protections locales approuvées. Le namespace seul ne sépare pas les ports de sa boucle locale. Utiliser un espace de fichiers isolé, sans données personnelles, jetons de connexion, montage d’un service existant ni socket Docker. Un namespace réseau ne protège pas les fichiers, les sockets Unix ni les processus du même utilisateur.

```bash
NS=m5-qual-CRENEAU_UNIQUE
LAB_USER=COMPTE_DEDIE
ip netns list
sudo ip netns add "$NS" && sudo ip -n "$NS" link set lo up
sudo ip -n "$NS" -br address
sudo ip -n "$NS" route show
sudo ip -n "$NS" -6 route show
```

Si la création échoue, arrêter. Ne jamais réutiliser un nom existant. Seule `lo` doit apparaître, sans route externe, interface physique, bridge ni veth. L’admin consigne le nom, l’inode et le compte. Pour chaque terminal de campagne, l’encadrant ouvre une session sans privilèges dans ce même namespace. Les chemins ci-dessous sont fournis par l’équipe. Réserver quatre terminaux distincts pour le moteur, le proxy, le banc et la supervision. Le compte du banc doit pouvoir lire les poids autorisés sans pouvoir les modifier.

```bash
LAB_HOME=/CHEMIN_PRIVE/COMPTE_DEDIE
sudo ip netns exec "$NS" runuser -u "$LAB_USER" -- env -i \
  HOME="$LAB_HOME" PATH=/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 TERM=xterm \
  bash --noprofile --norc
```

Dans chaque terminal, vérifier `id -u` (différent de 0), `readlink /proc/self/ns/net` (même inode), `ip -br address` et `ss -H -lnt`. Aucun secret à transmettre dans une commande `sudo`. Conserver un terminal d’administration distinct pour la clôture. [Manuel ip-netns](https://man7.org/linux/man-pages/man8/ip-netns.8.html)

### B2 · Préparer les chemins, les ports et les environnements

Dans le premier terminal de test, identifier un dépôt local approuvé et des environnements Python déjà provisionnés. Réserver un chemin privé **neuf** hors du dépôt. Remplacer les chemins et les ports. Les commandes suivantes créent uniquement les répertoires de campagne. En cas d’échec, s’arrêter.

```bash
umask 077
set +x
set +o history
unset HISTFILE
REPO=/CHEMIN_APPROUVE/localvibecoding-lab
LAB="$HOME/m5-CRENEAU_UNIQUE"
BENCH_ENV=/CHEMIN_APPROUVE/venv-bench
ENGINE_ENV=/CHEMIN_APPROUVE/venv-vllm
PROXY_ENV=/CHEMIN_APPROUVE/venv-litellm
CLIENT_BIN=/CHEMIN_APPROUVE/bin
GW=4300
ENGINE=8300
PG=55432
ALIAS=lab-gpu
mkdir -m 700 -- "$LAB" && mkdir -m 700 -- "$LAB/cache" "$LAB/series"
cd "$REPO"
git status -sb
git rev-parse HEAD
git ls-files --error-unmatch benchmarks/agents/linux_runner.py
ss -H -lnt "( sport = :$GW or sport = :$ENGINE or sport = :$PG )"
```

Le commit doit être approuvé et l’arbre propre. Contrôler que les trois ports sont distincts et libres **dans le namespace** avant tout démarrage. Reprendre les variables communes dans chaque terminal sans répéter `mkdir`. Ne jamais réutiliser un ancien répertoire de résultats. L’équipe doit fournir les dépendances hors ligne. Si un outil manque, consigner le blocage et suspendre la préparation.

```bash
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 DO_NOT_TRACK=1 VLLM_NO_USAGE_STATS=1
export XDG_CACHE_HOME="$LAB/cache" PYTHONDONTWRITEBYTECODE=1
export PATH="$BENCH_ENV/bin:$CLIENT_BIN:/usr/local/bin:/usr/bin:/bin"
python --version
python -m pip check
LOOPBACK=$(python -B -c 'from benchmarks.agents.linux_gateway import HOST; print(HOST)') || exit 1
test -n "$LOOPBACK" || exit 1
"$ENGINE_ENV/bin/python" -m pip check
"$PROXY_ENV/bin/python" -m pip check
"$ENGINE_ENV/bin/python" -I -B -c 'import torch; print(torch.__version__, torch.version.cuda)'
"$ENGINE_ENV/bin/vllm" --version
"$PROXY_ENV/bin/litellm" --version
claude --version
opencode --version
command -v git nvidia-smi claude opencode
sha256sum .github/ci/requirements-portable.lock benchmarks/agents/scenarios/tasks.json \
  benchmarks/agents/fixture.py benchmarks/agents/evaluator.py scripts/bis_tools.py \
  benchmarks/agents/linux_runner.py benchmarks/agents/linux_gateway.py benchmarks/agents/linux_metrics.py
```

La variable `LOOPBACK` reprend l’adresse IPv4 locale du lanceur. La définir dans chaque terminal depuis la racine du dépôt approuvé, après activation de l’environnement du banc. Ne pas la remplacer par une interface réseau de l’hôte. Pour le banc, utiliser Python 3.12 et le verrou portable. Les deux clients doivent fonctionner sans accès Internet, mise à jour ni installation à la première utilisation. Vérifier que leurs exécutables sont autonomes ou que leurs dépendances sont disponibles dans `/usr/bin:/bin`, le PATH réduit des sous-processus. Le lanceur retrouve les exécutables avant cette réduction. Valider que les binaires et le dépôt sont en lecture seule pour les agents.

### B3 · LLMFit et choix de configuration

Exécuter LLMFit dans le namespace, après validation de la version et du catalogue local. Les commandes ci-dessous ne demandent aucun lancement de modèle. Si la version exige une synchronisation réseau, arrêter et utiliser le calcul manuel de A5. Ne pas utiliser les fonctions de téléchargement, installation ou lancement.

```bash
llmfit --version
llmfit fit --help
llmfit recommend --help
llmfit fit
llmfit recommend --use-case coding --json > "$LAB/llmfit-prive.json"
```

Comparer les recommandations aux seuls poids approuvés. Relever le niveau d’adéquation, la quantification proposée, la mémoire estimée et le nombre de GPU détectés. Un débit estimé reste une hypothèse. Si LLMFit compte des cartes non réservées, ne pas utiliser ce résultat pour dimensionner la série. Retenir la même révision pour les deux agents. Vérifier séparément la prise en charge par vLLM de l’architecture et de la quantification. [LLMFit, commandes et compatibilité](https://github.com/AlexsJones/llmfit#readme) · [Matrice vLLM](https://docs.vllm.ai/en/stable/features/quantization/)

**Choix initial.** Utiliser TP=1 pour un modèle qui tient sur une carte. TP=2 seulement si les deux cartes sont réservées et la révision compatible. Sans NVLink, mesurer le coût des communications avant de privilégier TP=2. Si le partage tensoriel est incompatible, traiter tout autre parallélisme comme une nouvelle expérience. [Parallélisme vLLM](https://docs.vllm.ai/en/stable/serving/parallelism_scaling/)

### B4 · Figer les paramètres et tester le banc hors ligne

Exemple sur une carte. Pour deux cartes physiques 0 et 1, utiliser `GPU=(0 1)` et `TP=2`. Changer les valeurs selon l’inventaire réel. Utiliser le même ordre de cartes dans les deux terminaux.

```bash
GPU=(0)
TP=1
GPU_IDS=$(IFS=,; echo "$GPU[*]")
MODEL_DIR=/CHEMIN_AUTORISE/REVISION_AUTORISEE
PARSER=hermes
DTYPE=auto
QUANT=auto
CFG="$LAB/series/CONFIG_01"
mkdir -m 700 -- "$CFG"
"$ENGINE_ENV/bin/vllm" serve --help
"$PROXY_ENV/bin/litellm" --help
python -B -m unittest discover -s tests -p test_linux_agent_benchmark.py -v
python -B -m unittest discover -s tests -p test_agent_benchmark.py -v
python -B -m benchmarks.agents.linux_runner --rounds 3 --model "$ALIAS" \
  --gateway-port "$GW" --engine-port "$ENGINE" --relay-port 0 --gpu "${GPU[@]}" > "$CFG/plan.json"
```

Ces tests utilisent des simulations, une boucle locale éphémère et des répertoires temporaires. Vérifier le verrou, l’arrêt du groupe Linux, les contrôles d’accès et les exports. Le plan sans `--run` ne contacte aucun service. Vérifier `mode=plan`, 48 lignes dans `trials` et 24 passages par agent. Conserver la date UTC, l’empreinte des fichiers, la révision, le format, la précision, le gabarit, les GPU, les ports et les versions dans un manifeste privé. Une configuration différente reçoit un nouveau dossier.

**Tool calling** : pour Qwen3 avec gabarit de style Hermes, vérifier `hermes`. Pour Qwen3-Coder compatible XML, vérifier `qwen3_xml`. Ne pas choisir le parseur uniquement par le nom du modèle. La version installée doit accepter le parseur, les rôles d’outil et le retour des résultats. Le banc ajoute `/no_think` et demande une température nulle. Relever l’effet réel des réglages. [Qwen, appels de fonctions](https://qwen.readthedocs.io/en/latest/framework/function_call.html) · [vLLM, parseurs](https://docs.vllm.ai/en/stable/features/tool_calling/)

### B5 · Base et configuration LiteLLM

Demander à l’encadrant de préparer une base PostgreSQL **vierge**, un rôle dédié sans privilèges élevés, les migrations compatibles et une écoute `$LOOPBACK:$PG` dans ce namespace. Réserver une instance PostgreSQL propre à la campagne. Utiliser SCRAM-SHA-256 et une procédure de retrait convenue. La clé maître de campagne et l’URL de la base doivent venir du gestionnaire approuvé, jamais d’un fichier Git.

Créer uniquement la configuration privée de cette série. Dans le terminal Proxy, reprendre les variables communes, notamment `CFG`. Le bloc suivant utilise l’alias `lab-gpu` et le port choisi. Utiliser une nouvelle configuration si le port ou l’alias change.

```bash
( set -C
  cat > "$CFG/litellm.yaml" <<YAML
model_list:
  - model_name: $ALIAS
    litellm_params:
      model: hosted_vllm/$ALIAS
      api_base: http://$LOOPBACK:$ENGINE/v1
general_settings:
  master_key: os.environ/LITELLM_MASTER_KEY
  database_url: os.environ/DATABASE_URL
  store_model_in_db: false
  store_prompts_in_spend_logs: false
  disable_spend_logs: false
  disable_error_logs: true
  disable_requester_ip_address_logging: true
litellm_settings:
  telemetry: false
  turn_off_message_logging: true
  redact_user_api_key_info: true
  require_auth_for_metrics_endpoint: true
  num_retries: 0
  request_timeout: 90
YAML
)
stat -c '%a %n' "$CFG/litellm.yaml"
```

Vérifier `600`, le schéma compatible avec la version de LiteLLM, l’absence de route secondaire et la résolution du chemin `/v1` sans doublon. Le mode de lancement et la base doivent être validés par les encadrants. Les commandes de démarrage suivent en C. [LiteLLM, vLLM](https://docs.litellm.ai/docs/providers/vllm) · [Paramètres du proxy](https://docs.litellm.ai/docs/proxy/config_settings) · [Clés virtuelles](https://docs.litellm.ai/docs/proxy/virtual_keys)

## C · Chargement et pilote — autorisation explicite d’inférence

**Arrêt avant ce bloc si l’accord porte uniquement sur l’inventaire ou la préparation.** Confirmer le budget, le temps restant, les GPU, la base et la version des outils. Vérifier que les fichiers du modèle sont locaux et que personne d’autre n’utilise les GPU. Interdire les fournisseurs externes. Garder un terminal de supervision distinct.

### C1 · Démarrer vLLM au premier plan

Dans le terminal Moteur, reprendre les variables communes, les paramètres B4 et les variables hors ligne de B2, sans recréer les dossiers. Contrôler `TP`, les indices et la compatibilité des options avec `vllm serve --help`. Utiliser `QUANT=auto` pour laisser vLLM lire la configuration des poids. Utiliser `awq` ou `gptq` uniquement pour une révision correspondante et compatible. Un réglage 4 bits ne transforme pas automatiquement des poids BF16 en AWQ. Noter le type réellement chargé. [vLLM, options de service](https://docs.vllm.ai/en/stable/cli/serve/)

```bash
test -d "$MODEL_DIR" && test "$TP" -eq "${#GPU[@]}" || exit 1
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES="$GPU_IDS"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1
QARGS=()
case "$QUANT" in
  auto) ;;
  awq|gptq) QARGS=(--quantization "$QUANT") ;;
  *) exit 1 ;;
esac
date -u +%FT%TZ
"$ENGINE_ENV/bin/vllm" serve "$MODEL_DIR" \
  --host "$LOOPBACK" --port "$ENGINE" --served-model-name "$ALIAS" \
  --tensor-parallel-size "$TP" --dtype "$DTYPE" "${QARGS[@]}" \
  --max-model-len 4096 --max-num-seqs 1 --gpu-memory-utilization 0.80 \
  --disable-prefix-caching --generation-config vllm --disable-log-requests \
  --enable-auto-tool-choice --tool-call-parser "$PARSER"
```

Le budget moteur de 80 % est un point de départ. Le seuil d’arrêt du banc est distinct. Sur deux cartes, confirmer que `CUDA_VISIBLE_DEVICES` sélectionne exactement les GPU réservés. Au besoin, comparer les UUID avec l’équipe. Le moteur doit être accessible sans clé au superviseur pour `/v1/models` et `/metrics`. Réserver son accès au namespace privé. Si la politique exige une authentification vLLM ou une isolation plus forte entre processus, suspendre et adapter le banc après revue. Ne pas contourner la politique locale.

Dans le terminal Supervision, vérifier uniquement l’instance de campagne. Garder le temps de démarrage séparé du temps de première réponse. Aucun appel de génération dans ce contrôle.

```bash
date -u +%FT%TZ
ss -H -lnt "( sport = :$ENGINE or sport = :$GW or sport = :$PG )"
curl --noproxy '*' -fsS --max-time 5 "http://$LOOPBACK:$ENGINE/health" -o /dev/null
curl --noproxy '*' -fsS --max-time 5 "http://$LOOPBACK:$ENGINE/v1/models" |
  python -I -B -c 'import json,sys; print([(m["id"],m.get("max_model_len")) for m in json.load(sys.stdin)["data"]])'
curl --noproxy '*' -fsS --max-time 5 "http://$LOOPBACK:$ENGINE/metrics" |
  grep -E '^vllm:(kv_cache_usage_perc|num_requests_waiting|num_preemptions_total)(\{| )'
nvidia-smi --query-gpu=index,memory.used,memory.free,utilization.gpu,temperature.gpu --format=csv
```

Attendre exactement l’alias choisi et `4096`. Vérifier la présence des trois métriques. Si une série manque, noter la limitation et convenir d’une supervision compensatoire avant de poursuivre. Le cache KV est une fraction de 0 à 1. [Métriques vLLM](https://docs.vllm.ai/en/stable/usage/metrics/)

### C2 · Démarrer LiteLLM et vérifier les refus

Dans le terminal Proxy uniquement, utiliser le mécanisme de secrets approuvé. Si l’équipe autorise une saisie interactive, voici l’équivalent Bash avec saisie masquée. Ne jamais coller les valeurs dans une ligne de commande. Les variables de ce processus restent potentiellement visibles à son propriétaire et à l’administrateur. Protéger le compte, ne pas enregistrer de session et interdire l’accès aux autres utilisateurs.

```bash
set +x
set +o history
unset HISTFILE
read -rsp 'Clé maître de campagne : ' LITELLM_MASTER_KEY && printf '\n'
read -rsp 'URL de la base dédiée : ' DATABASE_URL && printf '\n'
test -n "$LITELLM_MASTER_KEY" && test -n "$DATABASE_URL" || exit 1
export LITELLM_MASTER_KEY DATABASE_URL
exec "$PROXY_ENV/bin/litellm" --host "$LOOPBACK" --port "$GW" \
  --config "$CFG/litellm.yaml" --num_workers 1
```

Dans Supervision, contrôler les ports et les codes HTTP. Le proxy doit refuser le catalogue sans clé et avec une valeur fictive. Un code 200 sur `/v1/models` sans clé bloque le pilote. Vérifier également l’absence de route de repli, de journalisation du contenu et de télémétrie. Vérifier le refus des métriques sans clé. Le point de santé du moteur est distinct de celui du proxy. Éviter `/health` sur LiteLLM, qui peut déclencher une requête au modèle.

```bash
BASE="http://$LOOPBACK:$GW"
ss -H -lnt
for path in /health/liveliness /v1/models /metrics; do
  curl --noproxy '*' -sS --max-time 5 -o /dev/null -w "$path %{http_code}\n" "$BASE$path"
done
curl --noproxy '*' -sS --max-time 5 -o /dev/null -w 'Clé fictive %{http_code}\n' \
  -H 'Authorization: Bearer INVALID' "$BASE/v1/models"
```

Accepter 401 ou 403 pour l’accès au catalogue refusé. Pour la santé, vérifier le code attendu pour la version et la politique d’authentification. Un `404` sur les métriques signifie que la route est absente, pas qu’un contrôle IAM l’a protégée. Seule la boucle locale doit écouter. Contrôler que la base et la passerelle appartiennent à cette campagne.

### C3 · Identités temporaires et connexion des agents

Le superviseur crée une clé par tentative via `/key/generate`, limitée à l’alias, 30 minutes, 8 RPM, 8 192 TPM et une requête simultanée. Il vérifie le catalogue, révoque via `/key/delete` et exige ensuite 401/403. Le préchauffage reçoit sa propre clé. Les clients ne reçoivent qu’un jeton aléatoire du relais. Ne pas créer de clé permanente ni communiquer la clé maître aux agents.

| Client | Route du relais | Connexion préparée par le banc |
| --- | --- | --- |
| Claude Code CLI | `/v1/messages` | `ANTHROPIC_BASE_URL` sur la boucle locale, `ANTHROPIC_MODEL=lab-gpu`, jeton temporaire, MCP strict |
| OpenCode | `/v1/chat/completions` | fournisseur `lab`, URL locale terminée par `/v1`, modèle `lab/lab-gpu`, `LAB_OPENCODE_KEY` pour le relais |

Les profils, le dépôt Git temporaire et la fixture MCP stdio sont recréés à chaque passage. Le relais vérifie le modèle, la route, les outils et le format avant de transmettre à LiteLLM. Les agents ne doivent pas joindre directement le moteur. Utiliser exclusivement le lanceur, sans ouvrir de session interactive. Les outils GitHub réels, les services partagés et Claude Desktop restent hors du banc.

Dans le terminal Banc sans privilèges, reprendre les variables B2 et B4, sans recréer les dossiers. Vérifier le bon namespace, le répertoire courant et le chemin des clients. Définir la fonction suivante dans ce shell. La clé est lue à chaque invocation, transmise par un tube privé au descripteur 3, puis retirée du shell. Le lanceur ferme ce descripteur avant de créer les agents. Si l’équipe fournit un provisionneur, lui faire alimenter ce même descripteur. Ne jamais écrire la clé sur disque ou dans un argument.

```bash
set +x
set +o history
unset HISTFILE LITELLM_MASTER_KEY DATABASE_URL
cd "$REPO" || exit 1
run_m5() {
  local admin_value rc
  [[ $(id -u) != 0 && -d "$CFG" && -n "$ALIAS" ]] || return 1
  [[ ! -e "$CFG/$1" && ! -L "$CFG/$1" ]] || return 1
  local target="$1"
  shift
  read -rsp 'Clé maître de campagne : ' admin_value || return 1
  printf '\n'
  [[ -n "$admin_value" ]] || return 1
  python -B -m benchmarks.agents.linux_runner --run "$@" \
    --model "$ALIAS" --gpu "${GPU[@]}" --gateway-port "$GW" --engine-port "$ENGINE" \
    --relay-port 0 --vram-limit 0.90 --output "$CFG/$target" --admin-fd 3 \
    3< <(printf '%s\n' "$admin_value")
  rc=$?
  unset admin_value
  return "$rc"
}
```

**Important.** `--run` active réellement les clients. La commande du plan B4 est la seule à utiliser pour une simple répétition hors ligne. Le répertoire de sortie doit être inexistant. Si les encadrants imposent une limite VRAM inférieure, adapter `--vram-limit` avant la première paire et conserver la même valeur sur toute la série. La procédure de qualification concerne uniquement le compte et les services du créneau.

### C4 · Pilote MCP en deux paires

Si la préparation n’a pas permis de confirmer l’isolation des processus ou les contrôles d’accès, arrêter ici. Avant la première paire, vérifier que le moteur vient de démarrer et que personne n’a envoyé de requête de génération. Le premier essai mesure la première inférence **après disponibilité**. Il exclut le chargement des poids et les opérations internes de démarrage. Mesurer ces opérations séparément.

```bash
run_m5 pilote-1 --pilot-pair 1
python -B -m benchmarks.agents.summarize "$CFG/pilote-1/results.json"
```

Ordre : OpenCode à froid puis Claude Code à chaud. Vérifier deux lignes, les statuts HTTP, les compteurs d’usage, le verdict et les appels réels de `get_number`. La fixture renvoie 37. Le succès exige une trace d’outil et la réponse attendue. Une simple réponse `37` sans outil échoue. Contrôler le retour structuré et le passage du résultat vers le modèle à partir des événements et du verdict, sans enregistrer le contenu des requêtes.

Si la paire est saine, arrêter **uniquement** le moteur de campagne avec `Ctrl+C` dans son terminal. Attendre la fin de ses processus et la restitution de sa VRAM. Relancer C1 à paramètres identiques, puis vérifier sa disponibilité. Ne pas préchauffer entre le redémarrage et la seconde paire.

```bash
run_m5 pilote-2 --pilot-pair 2
python -B -m benchmarks.agents.summarize "$CFG/pilote-2/results.json"
```

Ordre inverse : Claude Code à froid puis OpenCode à chaud. Les quatre tentatives sont hors score. Si un outil reste du texte, vérifier gabarit et parseur. Si une seule route échoue, examiner la traduction LiteLLM et le format du client. Ne pas relancer à l’aveugle. Garder les échecs et demander une nouvelle décision en cas de changement de configuration.

**Point d’arrêt C.** Présenter les quatre verdicts, la latence, les tokens disponibles, les pics de VRAM et la confirmation de révocation. Poursuivre seulement avec l’accord de l’équipe, les deux protocoles fonctionnels, les quatre verdicts MCP positifs, des ressources stables et un créneau suffisant.

## D · Campagne de 48 essais par configuration

**Autorisation distincte après le pilote.** Une seule pile et un seul agent à la fois. Prévoir jusqu’à 72 minutes pour 48 délais clients de 90 secondes, plus le préchauffage, les appels d’administration, les sondes et la clôture. Ce calcul ne constitue pas un délai global garanti. Arrêter avant l’échéance de réservation.

### D1 · Exécution et surveillance

Le lanceur préchauffe le modèle hors score. Il enchaîne huit scénarios × deux clients × trois répétitions, en alternant l’ordre de passage. Les scénarios couvrent MCP, génération, lecture, correction, tests, refactorisation, réparation et permissions. L’évaluateur vérifie les fichiers et les traces, sans exécuter le code produit comme programme. Les refus attendus font partie du test de permissions.

```bash
run_m5 campagne --rounds 3
```

Le banc conserve les résultats après chaque tentative. Ne pas lancer deux campagnes dans le même namespace. Les profils et fichiers temporaires sont privés. Un changement de modèle, quantification, TP, contexte, parseur, version ou cache crée une nouvelle configuration, un nouveau pilote et un nouveau dossier. Garder les autres paramètres identiques pour isoler l’effet du changement.

Dans le terminal Supervision, observer les GPU réservés avec les indices physiques et la mémoire hôte. Arrêter la surveillance par `Ctrl+C` dans ce terminal seulement.

```bash
nvidia-smi --id="$GPU_IDS" --query-gpu=index,memory.used,memory.free,utilization.gpu,temperature.gpu,power.draw --format=csv -l 1
```

```bash
free -h
df -h -- "$CFG"
ss -H -lnt
ss -H -nt state established
```

Le superviseur échantillonne les ressources avant, pendant et après chaque tentative. La cadence visée est d’une seconde, selon le temps de réponse des sondes. Une connexion courte peut échapper à la surveillance. Le namespace et le contrôle des clients sont indispensables.

| Signal | Décision |
| --- | --- |
| Moins de 4 096 Mio de RAM disponible, quota du compte plus strict ou swap en hausse | Suspendre. Vérifier la marge réelle avant toute reprise. |
| VRAM au-dessus de 90 % sur une carte, seuil local plus strict ou mesure obligatoire absente | Arrêter. Vérifier la réservation et la répartition des poids. |
| Cache KV supérieur à 90 % sur trois mesures consécutives ou au moins deux préemptions dans une tentative | Suspendre. Examiner le cache, les files et la configuration. |
| CUDA OOM, erreur pilote, surchauffe, limite de puissance, disque presque plein ou autre utilisateur sur les GPU | Arrêt immédiat, prévenir le responsable. |
| Route inattendue, exposition de secret, accès direct au moteur, clé non révoquée, erreur 401/403 inattendue | Arrêt immédiat et traitement de l’incident. Ne pas affaiblir les contrôles. |
| Délai de 90 s, erreur 429, 5xx, réponse tronquée ou échec d’outil | Conserver le résultat. Un timeout isolé peut laisser la série continuer. Suspendre manuellement si les échecs se répètent ou si l’origine est inconnue. |

Le lanceur n’impose ni limite de température ni plafond de durée globale. La supervision humaine reste nécessaire. Si une tentative est interrompue, ne pas compléter artificiellement les lignes manquantes et ne pas réutiliser le dossier. Le lanceur Linux ne fournit pas de reprise automatique.

### D2 · Vérifier CSV, JSON et ordre des essais

Les fichiers `results.json` et `results.csv` sont écrits séparément. Après interruption, vérifier leur cohérence avant analyse. Les résultats du pilote restent séparés de la campagne principale.

```bash
python -B - "$CFG" <<'PY'
import csv, json, pathlib, sys
from collections import Counter
p = pathlib.Path(sys.argv[1])
plan = json.loads((p / "plan.json").read_text())
folder = p / "campagne"
rows = json.loads((folder / "results.json").read_text())
with (folder / "results.csv").open(newline="", encoding="utf-8") as f:
    table = list(csv.DictReader(f))
order = [[r[k] for k in ("repetition", "case", "agent", "thermal")] for r in rows]
if len(table) != len(rows) or order != plan["trials"][:len(rows)]:
    raise SystemExit("Incohérence de longueur ou d'ordre")
for row, csv_row in zip(rows, table):
    for k, v in row.items():
        expected = json.dumps(v) if isinstance(v, (list, dict)) else "" if v is None else str(v)
        if csv_row.get(k) != expected:
            raise SystemExit("Divergence CSV/JSON")
print("Réalisés / prévus", len(rows), len(plan["trials"]))
print("Répartition", Counter(r["agent"] for r in rows))
print("Succès", Counter(r["agent"] for r in rows if r["success"]))
if len(rows) != 48 or len(plan["trials"]) != 48:
    raise SystemExit("Série partielle ou plan différent")
PY
python -B -m benchmarks.agents.summarize "$CFG/campagne/results.json" > "$CFG/synthese.json"
sha256sum "$CFG/campagne/results.json" "$CFG/campagne/results.csv" "$CFG/synthese.json"
```

Comparer aussi les empreintes des tâches, des fixtures et de l’évaluateur entre séries. Le résumé donne les médianes et le nombre d’observations disponibles par agent, tâche et état thermique. Les valeurs absentes sont `null` en JSON et vides en CSV. Ne pas les remplacer par zéro.

### D3 · Comparer sans confondre les mesures

| Mesure | Méthode de lecture |
| --- | --- |
| Réussite | `success` sur 24 essais par agent pour la série complète. Sur série partielle, afficher réussites, essais terminés et 24 prévus. |
| Première tentative | `first_attempt` porte sur la première répétition. `first_pass` indique un succès sans erreur d’outil ni correction. |
| Latence | `seconds` couvre le workflow client et son évaluation. `ttft` mesure le premier texte visible côté relais pour la première requête. Lire `ttft_all` et `tool_ttft_all` pour les autres événements. |
| Tokens et débit | `input` et `output` totalisent les usages complets. `output / seconds` donne le débit de bout en bout, pas la vitesse de décodage du GPU. Pour le moteur, utiliser des compteurs vLLM vérifiés sur une fenêtre isolée et préciser la durée. |
| Appels et erreurs | Comparer `tool_ok`, `tool_errors`, `tool_denied`, `corrections`, `http`, `timeout` et `stop`. Un refus attendu sur `permissions` peut constituer un succès. |
| Ressources | Lire `gpu` par carte, `ram_peak` en Mio, `cpu_mean` et `cpu_peak` en %, `kv_peak`, `queue_peak` et `preemptions`. `vram_peak` est le maximum d’une carte, pas la somme. |

Présenter les trois valeurs individuelles par tâche et la médiane avec son effectif. Comparer les deux agents sur les mêmes scénarios et répétitions. Séparer les réponses réussies des échecs rapides. Ne pas tirer de conclusion d’un P95 sur trois observations. Pour comparer des modèles, garder l’agent constant. Séparer les séries TP=1 et TP=2 et les variantes quantifiées. Si le volume de données le permet, tester une seule modification à la fois. Les résultats Windows/Ollama constituent une référence historique distincte.

**Fiche à remplir par configuration**

| Configuration | Agent | Réussites / terminés / prévus | Première répétition | Latence médiane (n) | TTFT médian (n) | Tokens sortants (n) | VRAM par GPU | Incidents |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| À renseigner | Claude Code CLI | — / — / 24 | — / 8 | — | — | — | — | — |
| À renseigner | OpenCode | — / — / 24 | — / 8 | — | — | — | — | — |

Joindre les écarts de protocole et les causes des données manquantes. La décision privilégie la réussite objective, les permissions et la stabilité avant la vitesse. Si les données sont insuffisantes, conclure « qualification incomplète ».

## E · Arrêt, nettoyage et retour arrière

Convenir de la procédure avec l’encadrant avant le premier lancement. En urgence, interrompre d’abord le banc avec `Ctrl+C` dans son terminal. Attendre la sortie du superviseur et la révocation. En cas d’arrêt brutal, le délai de 30 minutes ne remplace pas une vérification.

1. **Conserver les preuves.** Vérifier les exports et noter l’heure UTC, le dernier scénario, le motif d’arrêt, les checksums et les incidents. Masquer les identifiants, UUID, chemins, adresses, journaux et noms de comptes avant partage.
2. **Contrôler l’IAM tant que LiteLLM est actif.** Demander à l’administrateur de vérifier la base dédiée et les clés de cette session préfixées `agent-bench-`. En cas d’échec de révocation, révoquer uniquement les identités de la campagne via l’interface d’administration approuvée. Vérifier le refus après révocation. Si le proxy est indisponible, isoler la pile et demander à l’équipe de traiter la base avant toute remise en service.
3. **Arrêter la pile dans l’ordre inverse.** Fermer le proxy au premier plan puis vLLM avec `Ctrl+C` dans leurs terminaux. L’encadrant arrête uniquement le PostgreSQL dédié par le mécanisme de lancement prévu. Ne jamais utiliser un arrêt global, un filtre par nom de processus ou un reset GPU. Vérifier la libération des ports et la mémoire par carte.
4. **Restituer les ressources.** Fermer les shells du namespace. L’administrateur vérifie les processus puis retire uniquement le namespace créé en B1, si vide. Contrôler les services et l’occupation des cartes depuis l’hôte, en comparant avec l’état initial.
5. **Traiter les artefacts.** L’encadrant décide du sort de la base réduite au périmètre de test, des caches et du répertoire privé. Après validation de l’export, retirer les secrets temporaires, profils et traces selon la politique de rétention. Conserver uniquement les agrégats autorisés et leur manifeste expurgé.

Dans le terminal d’administration de l’hôte, avec le nom exact consigné en B1 :

```bash
sudo ip netns pids "$NS"
sudo ip -n "$NS" -br address
nvidia-smi --query-gpu=index,memory.used,memory.free,utilization.gpu --format=csv
ss -H -lnt
```

**Suppression soumise à accord.** Un seul PID restant, un nom incertain ou une erreur d’inventaire impose de suspendre la suppression. Si le namespace est vide, dédié à ce créneau et confirmé par l’encadrant :

```bash
sudo ip netns del "$NS"
ip netns list
```

**Retour arrière.** Conserver les services de l’hôte dans leur état initial. Aucun fichier système ni service partagé ne doit avoir été reconfiguré. Si une anomalie est constatée, transmettre l’heure et le périmètre aux administrateurs et leur laisser la restauration. Avant de partir, obtenir la confirmation des révocations, de la restitution GPU, de l’arrêt des instances de test et du traitement des artefacts.

### Références du laboratoire

- [Lanceur Linux et prérequis](../benchmarks/agents/README.md)
- [Protocole des agents sur la machine 5](machine5-agent-benchmark.md)
- [Choix de l’isolation et du relais](adr/0012-linux-agent-benchmark.md)
- [Plan de qualification GPU](gpu-qualification-plan.md)
- [Politique de sécurité](../security/SECURITY.md)
