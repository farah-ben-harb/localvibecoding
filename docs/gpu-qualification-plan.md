# Qualification prévue sur la machine 5

Ce protocole concerne un serveur Ubuntu annoncé avec deux GPU de 20 Go. Aucun essai distant n’a été réalisé. Les modèles, les versions et les ressources libres restent à inventorier sur place. L’objectif est de reproduire les comparaisons par modèle, avec les mêmes tâches et une seule exécution active.

## Préparer l’environnement

Réserver le créneau et les GPU auprès de l’équipe responsable. Utiliser un compte sans privilèges, un répertoire isolé et les modèles déjà autorisés. N’utiliser que les données fictives du banc. Relever les versions avec les commandes suivantes et consigner les résultats sans identifiants personnels.

```bash
uname -sr
free -h
df -h .
nvidia-smi --query-gpu=index,name,memory.total,memory.free,driver_version --format=csv
nvidia-smi topo -m
vllm --version
vllm serve --help
python -m pip check
```

Inventorier les répertoires de modèles mis à disposition sur la machine 5. Pour chaque candidat, relever la révision, le format des poids, la quantification, le tokenizer, le gabarit de dialogue, la fenêtre et la compatibilité des outils. Commencer par le même Qwen3 1.7B s’il existe. Documenter les écarts de format avec Ollama. Traiter chaque autre modèle comme une expérience distincte.

## Adapter les composants

Le lanceur actuel dépend des Jobs Windows, de DPAPI, du verrou `msvcrt` et de la découverte de modèles Ollama. Préparer un adaptateur Linux avant toute exécution. Conserver les tâches, les schémas MCP et l’évaluateur Python. Remplacer le Job par un groupe de processus dédié, le verrou par `flock`, DPAPI par le gestionnaire de secrets approuvé et les chemins des clients par les exécutables Linux épinglés. Vérifier les profils vierges, les permissions et l’absence de clés GitHub dans l’environnement. Limiter les sorties réseau au loopback avec les contrôles du serveur.

Sur une instance LiteLLM séparée, conserver les routes Chat Completions et Messages, les restrictions de format et la base de compteurs. Pointer l’alias de test vers le serveur compatible OpenAI de vLLM sur `127.0.0.1:8000/v1`. Vérifier l’authentification, les quotas, le retour d’outil et le streaming sur les deux routes avant le benchmark. Éviter les accès directs des clients au moteur.

## Dimensionner vLLM

Commencer avec un seul GPU si les poids, le cache KV et les allocations temporaires tiennent dans la mémoire libre. Utiliser les deux GPU pour un modèle qui le nécessite et qui supporte le parallélisme tensoriel. Mesurer chaque GPU séparément. La mémoire des deux cartes ne constitue pas un espace unique de 40 Go. [Guide du parallélisme vLLM](https://docs.vllm.ai/en/stable/serving/parallelism_scaling/)

Exemple à adapter après contrôle des options disponibles. `MODEL_DIR` désigne un répertoire local et `PARSER` le parseur compatible avec le modèle choisi. Le plafond de 0,80 est un point de départ à ajuster aux ressources réservées. [Options de vLLM](https://docs.vllm.ai/en/stable/cli/serve/) · [Choix du parseur d’outils](https://docs.vllm.ai/en/stable/features/tool_calling/)

```bash
CUDA_VISIBLE_DEVICES=0 HF_HUB_OFFLINE=1 vllm serve "$MODEL_DIR" \
  --host 127.0.0.1 --port 8000 --served-model-name lab-gpu \
  --tensor-parallel-size 1 --max-model-len 4096 --max-num-seqs 1 \
  --gpu-memory-utilization 0.80 --enable-auto-tool-choice --tool-call-parser "$PARSER"
```

Pour la variante sur deux GPU, sélectionner les deux cartes réservées et passer `--tensor-parallel-size` à 2. Contrôler le gabarit et la gestion du raisonnement avec une sonde courte. Consigner les options réellement appliquées, notamment la température, le plafond de sortie et le cache de préfixes. Arrêter en cas de dépassement du budget, d’erreur CUDA ou d’interférence avec un autre utilisateur.

## Mesurer et restituer

Le [protocole agentique machine 5](machine5-agent-benchmark.md) fixe les candidats, le plan de passage, les contrôles d’outils et les critères de réussite. Les paramètres ci-dessous concernent cette série à un client actif. La charge multi-utilisateur suit une qualification distincte.

1. Mesurer le démarrage du serveur jusqu’à sa disponibilité. Réaliser deux paires de sondes MCP en inversant les clients. Distinguer chargement des poids, premier appel et inférence à chaud. Sous vLLM, le modèle est déjà chargé lorsque le premier client démarre.
2. À chaud, exécuter trois répétitions des huit tâches par client, dans des profils neufs. Conserver quatre tours, 90 s, 256 tokens de sortie, 8 RPM, 8 192 TPM et une requête concurrente. Renouveler et révoquer les clés temporaires.
3. Enregistrer la latence du client, le TTFT de la passerelle, les tokens, les outils, les refus et les verdicts. Interroger `/metrics` localement avant et après les essais pour les durées moteur, la file, le débit et le cache KV. Distinguer les compteurs cumulés des mesures individuelles. [Métriques vLLM](https://docs.vllm.ai/en/stable/usage/metrics/)
4. Échantillonner le CPU, la RAM et, pour chaque GPU, la VRAM, l’utilisation, la puissance et la température. Noter le pas de mesure et les charges concurrentes. Garder les séries incomplètes avec leurs motifs d’arrêt.
5. Comparer les médianes et effectifs par tâche, agent, modèle et configuration. Répéter séparément avec un contexte plus long si les ressources le permettent. Publier uniquement les statistiques anonymisées et le manifeste de configuration. Vérifier les révocations et restituer les ressources.

## Charge multi-utilisateur de phase 9

Ce protocole est prévu pour la machine 5 après autorisation. Aucune mesure serveur n’a été réalisée. Utiliser une instance LiteLLM isolée sur la boucle locale avec l’alias `lab-gpu`, les poids locaux approuvés et un modèle unique par série. Contrôler que le gabarit et les options désactivent le raisonnement pour la tâche numérique. Fixer la révision, le tokenizer, la température, le plafond de sortie et le contexte avant de comparer les variantes.

1. Relever les ressources de chaque carte et les versions. Qualifier d’abord un GPU avec `--tensor-parallel-size 1`. Évaluer ensuite deux GPU avec `--tensor-parallel-size 2` si le modèle le permet. Mesurer la VRAM et le coût des communications par carte. Garder le contexte à 4 096 pour la première série. Vérifier que les poids, le cache KV et la mémoire des opérations tiennent sur chaque GPU. [Parallélisme vLLM](https://docs.vllm.ai/en/stable/serving/parallelism_scaling/)
2. Fixer `--max-num-seqs` pour la série et consigner `--max-num-batched-tokens`, le budget GPU et la capacité du cache KV. Pour étudier le continuous batching, comparer les séquences en cours et en attente à chaque palier. Une limite de séquences inférieure au nombre de clients peut introduire une file. Mesurer son impact sur le TTFT. [Options de service](https://docs.vllm.ai/en/stable/cli/serve/)
3. Répéter le même scénario après redémarrage du moteur avec `--disable-prefix-caching` puis `--enable-prefix-caching` si disponibles. Exclure le préchauffage et conserver le même ordre de requêtes. Ajouter une série à préfixes distincts pour mesurer l’effet du partage. Relever les différences de compteurs `vllm:prefix_cache_hits` et `vllm:prefix_cache_queries` et diviser les premières par les secondes si le dénominateur est positif. [Cache de préfixes](https://docs.vllm.ai/en/stable/features/automatic_prefix_caching/)
4. Fournir une clé éphémère par utilisateur par le gestionnaire de secrets approuvé. Le client compatible vLLM lit les variables `LOAD_KEY_1` à `LOAD_KEY_N` et envoie les requêtes au proxy local. Prévoir des quotas identiques au-dessus du débit attendu, avec une seule requête en cours par identité. Le provisionnement, la révocation et la surveillance GPU sous Ubuntu restent à organiser séparément.

```bash
python benchmarks/load/load_runner.py --backend vllm --port 4000 --model lab-gpu --users 1 --duration 60 --timeout 30 --requests 20
```

Répéter après validation de chaque palier avec `--users 5`, puis `10`, `20` et `30`. Chaque lancement comporte un préchauffage séparé. Pour une série à un seul niveau, le client utilise exactement le nombre indiqué. Prévoir trois répétitions par configuration si le créneau le permet. Le palier suivant exige une vérification humaine des ressources et des objectifs. Le client surveille la RAM et le premier GPU. Un relevé indépendant des deux cartes est indispensable.

5. Mesurer la latence et le TTFT médians et P95, le nombre de succès et de réponses correctes, les tokens/s globaux et individuels, la file, les préemptions, la charge de chaque GPU et l’occupation du cache KV. Relever les noms réellement exposés sur `/metrics`, notamment `vllm:kv_cache_usage_perc` et `vllm:num_requests_waiting` si disponibles. Documenter les données manquantes. [Métriques vLLM](https://docs.vllm.ai/en/stable/usage/metrics/)
6. Suspendre la progression en cas de réponse incorrecte, de dépassement du délai, d’erreur CUDA ou de dépassement des ressources réservées. Comme seuils initiaux à valider avec l’équipe, arrêter si le cache KV dépasse 90 % durablement, si la RAM libre descend sous 4 Gio ou si le TTFT médian dépasse 5 s. Préserver les mesures partielles. Révoquer les clés et rendre les GPU après la série.
