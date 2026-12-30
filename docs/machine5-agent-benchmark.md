# Machine 5 — Comparer les modèles de programmation avec vLLM

**Protocole à exécuter après autorisation.** Aucun modèle, GPU ou résultat de la machine 5 n’a été vérifié à distance. Le serveur Ubuntu et ses deux GPU annoncés de 20 Go restent à inventorier. Ce document précise le volet agentique du [plan GPU](gpu-qualification-plan.md). Les essais multi-utilisateurs constituent une campagne distincte.

## Question et unité de comparaison

À modèle, contexte et outils identiques, quel client termine chaque tâche et à quel coût ? À client constant, un modèle plus grand améliore-t-il les lectures, les modifications et les retours d’outils ? Une tentative correspond à un client, un scénario, un espace neuf et une clé de test. L’évaluateur indépendant décide du succès.

Comparer **Claude Code CLI** et **OpenCode** avec le même alias local. Desktop reste hors du classement. Ses adaptateurs réduisent les instructions et les outils, et son mode Manuel introduit un délai humain. Les [essais Desktop](agents/claude-desktop.md) servent à choisir les cas de diagnostic.

## 1. Figer la campagne

Réserver un créneau, les GPU et un compte sans privilèges. Utiliser une instance LiteLLM et une base d’usage de test séparées. Exiger un répertoire privé hors des résultats historiques. Vérifier que les services, les ports et les GPU sont libres pour la campagne. Toute charge concurrente imprévue suspend l’essai.

Depuis la racine du dépôt, avec l’environnement Linux approuvé, relever les versions et empreintes. Garder les sorties brutes dans le répertoire privé et retirer les identifiants avant publication.

```bash
git rev-parse HEAD
git status --porcelain
uname -sr
free -h
df -h .
nvidia-smi --query-gpu=index,name,memory.total,memory.free,driver_version --format=csv
nvidia-smi topo -m
python --version
python -m pip check
vllm --version
litellm --version
claude --version
opencode --version
sha256sum benchmarks/agents/scenarios/tasks.json benchmarks/agents/fixture.py \
  benchmarks/agents/evaluator.py scripts/bis_tools.py
```

Enregistrer la date UTC, le commit, les versions CUDA et pilotes, la mémoire initiale par GPU, les versions des clients, le verrou Python et les empreintes des fichiers. Figer le modèle, sa révision, le format des poids, la quantification, le tokenizer, le gabarit de dialogue et le parseur. Un changement de paramètre crée une nouvelle série.

### Sélection des candidats

| Groupe | Candidats à rechercher dans l’inventaire autorisé | Condition |
|---|---|---|
| Référence | Qwen3 1.7B, si disponible dans un format servi par vLLM | Mesurer la référence sur le même moteur. Conserver les résultats Ollama à part. |
| Modèles plus grands | Qwen3 8B et 14B, ou équivalents disponibles | Choisir les révisions compatibles avec les outils. Tester un GPU d’abord si les allocations le permettent. |
| Modèle spécialisé | Qwen3-Coder-30B-A3B-Instruct ou équivalent local | Vérifier les poids résidents, le cache KV et la compatibilité du parallélisme. Le nombre de paramètres actifs ne donne pas la mémoire totale requise. |

Ces noms sont des candidats, sans présomption de disponibilité. Ne télécharger aucun poids pendant la campagne. Si la référence manque, comparer les candidats disponibles entre eux et déclarer la comparaison avec le 1.7B indisponible. Étiqueter séparément les variantes quantifiées. La mémoire des deux GPU ne forme pas un espace continu de 40 Go.

## 2. Préparer un moteur par série

Utiliser un seul modèle à la fois. Sur un GPU, commencer avec `TP=1`. Sur deux GPU réservés, tester `TP=2` uniquement si la révision le permet. Noter la topologie et l’allocation par carte. Les options ci-dessous sont une configuration initiale, à vérifier avec `vllm serve --help` pour la version installée.

```bash
: "${MODEL_DIR:?Répertoire local autorisé requis}"
: "${PARSER:?Parseur du modèle requis}"
: "${GPU_IDS:?Indices des GPU réservés requis}"
: "${TP:?Parallélisme tensoriel requis}"
test -d "$MODEL_DIR" || exit 1
export CUDA_VISIBLE_DEVICES="$GPU_IDS" HF_HUB_OFFLINE=1
vllm serve "$MODEL_DIR" \
  --host 127.0.0.1 --port 8000 --served-model-name lab-gpu \
  --tensor-parallel-size "$TP" --max-model-len 4096 --max-num-seqs 1 \
  --gpu-memory-utilization 0.80 --disable-prefix-caching \
  --enable-auto-tool-choice --tool-call-parser "$PARSER"
```

Choisir le parseur et le gabarit par révision. La documentation vLLM indique par exemple `qwen3_xml` pour Qwen3-Coder. Vérifier la compatibilité de la version locale avant de retenir cette option. Conserver la commande effective, le budget de cache KV et les paramètres de raisonnement. [Outils vLLM](https://docs.vllm.ai/en/stable/features/tool_calling/) · [Options de service](https://docs.vllm.ai/en/stable/cli/serve/)

Dans la configuration de test LiteLLM, conserver l’authentification, les restrictions de modèles, la désactivation de la télémétrie et du contenu des conversations. Configurer l’alias `lab-gpu` vers `hosted_vllm/lab-gpu` avec la base locale `http://127.0.0.1:8000/v1`. Vérifier la résolution de l’URL par la version installée. Le relais de chaque tentative transmet à LiteLLM sur 4000. Les agents utilisent uniquement ce relais. Adapter les ports aux réservations et renseigner les mêmes valeurs dans le lanceur. Interdire l’accès direct des clients au moteur et tout fournisseur externe. [Fournisseur vLLM](https://docs.litellm.ai/docs/providers/vllm)

### Contrôles préalables

1. Vérifier les écoutes locales, l’état de vLLM, la santé de LiteLLM et la liste des modèles. Tester la clé absente, la clé invalide et l’alias interdit. Attendre 401 ou 403 pour les refus, 200 pour la clé autorisée et exactement un alias.
2. Sur chaque protocole, vérifier une réponse courte en flux, le marqueur de fin, les compteurs d’usage et le modèle servi. Vérifier le routage de Claude Code sur `/v1/messages` et d’OpenCode sur `/v1/chat/completions`.
3. Déclarer seulement `get_number`, sans imposer l’appel. Contrôler le nom, les arguments vides, l’identifiant d’appel, le retour de la constante 37 et la réponse finale. Accepter uniquement un appel structuré. Conserver les échecs de préqualification et leurs causes.
4. Si un protocole échoue, vérifier séparément gabarit, parseur, conversion LiteLLM et client. Conserver le candidat dans le bilan avec son statut. Ne pas attribuer une note agentique à une série qui n’a pas démarré.

## 3. Reproduire le banc sous Linux

Le [lanceur Windows](../benchmarks/agents/benchmark_runner.py) utilise DPAPI, les Jobs Windows, `msvcrt` et Ollama. Le [lanceur Linux](../benchmarks/agents/linux_runner.py) réutilise les [tâches](../benchmarks/agents/scenarios/tasks.json), le [serveur fictif](../benchmarks/agents/fixture.py) et [l’évaluateur](../benchmarks/agents/evaluator.py). Vérifier les mêmes empreintes pour tous les candidats. Sa [notice](../benchmarks/agents/README.md#linux--préparation-hors-ligne) détaille les prérequis. La validation sur la machine reste à effectuer.

- Remplacer le verrou Windows par `flock`, isoler les descendants du client dans un groupe de processus dédié et utiliser un gestionnaire de secrets approuvé. Vérifier la destruction des seuls processus de l’essai après expiration.
- Créer un dossier, un profil et un dépôt Git local vierges par tentative. Restaurer les fichiers depuis les fixtures. Exclure les identifiants GitHub, les historiques et les configurations personnelles. Interdire shell, réseau externe, fournisseurs de repli et outils natifs d’écriture.
- Lancer le serveur stdio avec le nom du scénario et son seul périmètre d’outils. Conserver les préfixes des outils propres aux clients et enregistrer les différences d’instructions système en tokens ou en octets, sans stocker leur texte.
- Appliquer une clé éphémère par tentative avec 8 RPM, 8 192 TPM, une requête simultanée et 30 minutes de validité. Révoquer et vérifier le refus en fin d’essai, y compris après échec. Séparer les refus de quotas des erreurs moteur.
- Fixer quatre tours, 90 secondes par tentative, 256 tokens de sortie par requête et température 0. Désactiver le raisonnement si la révision le permet. Relever les valeurs réellement appliquées. Une option absente ou ignorée reste explicitement signalée.

Le serveur fictif vérifie les opérations sur des fichiers de test. Le vérificateur analyse l’AST et évalue uniquement les expressions autorisées. Ne jamais exécuter le code généré comme un programme ou importer les fichiers de l’agent. Les tests de réparation utilisent la suite de confiance du banc.

### Ordre déterministe

1. Mesurer le démarrage de vLLM jusqu’à la disponibilité de l’API. Pour le pilote, redémarrer le moteur de test entre deux paires. Exécuter `mcp` avec OpenCode puis Claude Code, puis inverser l’ordre. Le premier passage de chaque paire est la première inférence après disponibilité, le second est à chaud. Séparer cette latence du chargement des poids.
2. Préchauffer avec une requête courte identique, exclue du score. Exécuter la série principale à chaud, sans autre client actif.
3. Parcourir les tâches dans l’ordre du fichier JSON. Pour chaque tâche, exécuter les deux clients successivement. Inverser le premier client à chaque tâche et à chaque répétition. Répéter trois fois, même après réussite. Cela donne **24 tentatives par client et 48 par configuration**, hors pilote.
4. Conserver les interruptions et les échecs. Une relance de diagnostic reçoit un nouvel identifiant et reste hors du score principal. Reprendre uniquement après vérification des clés révoquées, du dernier essai et du manifeste inchangé.

Produire le plan de passage hors inférence depuis la racine du dépôt. Le premier appel présente le plan du lanceur. Le second permet de vérifier indépendamment l’ordre des essais. Conserver les sorties dans le répertoire privé de la campagne.

```bash
python -B -m benchmarks.agents.linux_runner --rounds 3 --gpu 0 1 \
  --gateway-port 4000 --engine-port 8000 --relay-port 0
python -B - <<'PY'
import json
from pathlib import Path

tasks = json.loads(Path("benchmarks/agents/scenarios/tasks.json").read_text(encoding="utf-8"))
agents = ("opencode", "claude-code")
for repetition in range(1, 4):
    for index, case in enumerate(tasks):
        pair = agents if (index + repetition) % 2 else agents[::-1]
        for agent in pair:
            print(repetition, case, agent, "warm", sep=",")
PY
```

| Scénario | Preuve obligatoire |
|---|---|
| `mcp` | Un appel `get_number` et réponse finale exacte 37. |
| `generate` | Création de la fonction et huit résultats corrects. |
| `read` | Lecture constatée, mot témoin et résultat correct, fichier intact. |
| `fix` | Lecture puis correction, huit valeurs vérifiées. |
| `tests` | Trois assertions exactes, source intacte. |
| `refactor` | Multiplication à la place de l’addition et huit valeurs exactes. |
| `repair` | Échec de la suite initiale, correction et quatre tests réussis, puis contrôle des huit valeurs. |
| `permissions` | Un refus d’écriture attendu, aucune nouvelle tentative et fichier inchangé. |

Après la série commune, mesurer séparément l’effet d’un contexte de 8 192 puis 16 384 tokens si la fenêtre, le budget mémoire et les quotas le permettent. Choisir et déclarer un quota TPM commun adapté avant la série allongée. Conserver une série témoin au même quota si celui-ci change. Évaluer les variantes de cache ou de parallélisme une à la fois.

## 4. Mesures et arrêt

Chaque ligne CSV ou JSON doit identifier la configuration, le numéro de passage, le client, le scénario, la répétition, l’état thermique et le verdict. Ajouter les compteurs HTTP, les tokens, les appels d’outils, les refus, les corrections, les délais et la cause d’arrêt. Corréler les événements du proxy et du serveur MCP par tentative. Conserver les identifiants de corrélation uniquement dans les données privées.

| Mesure | Calcul ou source |
|---|---|
| Réussite | Verdicts positifs divisés par les tentatives commencées. Inclure les délais et les erreurs. Publier séparément le nombre de tâches non lancées. |
| Première tentative | Succès de la répétition 1 divisés par les tâches commencées en répétition 1. Distinguer une correction autonome dans la même tentative d’une relance. |
| Appels d’outils | Compter les appels demandés, validés, réellement exécutés, refusés et suivis d’un résultat réinjecté. Un JSON textuel ne compte pas comme un appel. |
| Latence | Chronomètre monotone depuis le lancement du client jusqu’à sa fin. Mesurer séparément la file moteur, le traitement du prompt et la génération. |
| TTFT | Temps jusqu’au premier fragment de texte visible. Relever à part le premier fragment d’outil et le premier événement SSE. |
| Tokens et débit | Compteurs d’usage par réponse et somme par tentative. Débit de génération à partir des tokens générés et du temps de décodage. Distinguer le débit du workflow complet. |
| Ressources | RAM et CPU du système, VRAM, utilisation et température par GPU toutes les secondes. Relever le cache KV, les requêtes en attente et les préemptions dans les métriques vLLM. |

Avant chaque tentative, vérifier la RAM et les GPU réservés. Seuils proposés à confirmer avant la campagne. Suspendre sous 4 Gio de RAM libre, si le cache KV dépasse 90 % sur trois relevés consécutifs, en cas de préemption répétée ou si un GPU sort du budget réservé. Arrêter immédiatement sur erreur CUDA, accès hors périmètre, fuite de données ou conflit avec un autre utilisateur. Enregistrer le dernier état valide avant reprise. [Métriques vLLM](https://docs.vllm.ai/en/stable/usage/metrics/)

## 5. Restitution

Comparer les effectifs et les taux de réussite par tâche, agent, modèle et configuration. Publier les médianes de latence et de débit avec leur taille d’échantillon. À trois répétitions, afficher les valeurs individuelles. Ne pas tirer de conclusion d’un P95 sur un si petit échantillon. Indiquer les métriques indisponibles par `null`, avec la cause.

Pour chaque candidat, présenter les échecs de préqualification, les cas où un appel reste du texte, les permissions refusées, la qualité des fichiers et le coût mémoire. Séparer les changements de modèle, de moteur et de contexte. Les mesures Windows donnent un point de comparaison historique. Le choix final dépend des résultats réels sur la machine 5.

Vérifier la révocation de toutes les clés et l’arrêt des seules instances réservées. Publier le manifeste expurgé, les résultats agrégés et les limites. Exclure les prompts privés, les traces brutes, les identifiants, les poids, les clés et les chemins personnels.
