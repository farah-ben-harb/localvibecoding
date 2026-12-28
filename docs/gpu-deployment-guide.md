# Qualification proposée sur Ubuntu

Le serveur GPU n’a fait l’objet d’aucun déploiement ni essai. Les deux cartes NVIDIA de 20 Go annoncées, les modèles disponibles, les droits et les créneaux doivent être confirmés sur place. Les résultats Windows restent dans le [rapport final](final-validation.md).

## Préparer une instance isolée

Réserver les deux GPU, un compte de service et des répertoires dédiés. Relever les versions de l’OS, de CUDA, des pilotes, de Python, de vLLM et des clients. Vérifier les licences, la révision, le tokenizer et la fenêtre de chaque modèle autorisé. Épingler les dépendances Linux dans un verrou distinct du profil Windows. Ne pas importer les secrets DPAPI ni les sessions locales.

```bash
uname -sr
free -h
df -h .
nvidia-smi --query-gpu=index,name,memory.total,memory.free,driver_version --format=csv
nvidia-smi topo -m
vllm --version
vllm serve --help
```

| Windows validé | Équivalent Linux proposé |
|---|---|
| PowerShell et marqueurs de processus | Unités utilisateur systemd, contrôles de santé et arrêt par unité |
| DPAPI | Gestionnaire de secrets approuvé ou identifiants systemd chiffrés, accès par compte de service |
| Job Windows et espaces de travail isolés | Groupes de processus, cgroups, répertoires temporaires privés et restrictions réseau |
| Verrou `msvcrt` | `flock` sur un fichier dédié |
| `nvidia-smi` et psutil | Relevés par GPU, compteurs vLLM, psutil et métriques système |
| Prisma Windows | Génération Linux pour le moteur natif. Vérifier la connexion et les migrations avant démarrage. |

Les lanceurs Windows dépendent de DPAPI, de Win32 et de chemins de binaires spécifiques. Préparer les adaptateurs Linux et contrôler les permissions avant les essais. Les restrictions réseau doivent bloquer les sorties d’inférence et isoler les clients de PostgreSQL et du moteur. [Identifiants systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)

## Démarrage proposé

1. Préparer PostgreSQL sur `127.0.0.1:5432` avec une base dédiée, un rôle sans privilège global, SCRAM-SHA-256 et un filtre HBA local. Injecter `DATABASE_URL` par le gestionnaire de secrets. Appliquer les migrations sur le cluster neuf après contrôle du schéma. [Authentification PostgreSQL](https://www.postgresql.org/docs/17/auth-password.html)
2. Vérifier la disponibilité des cartes. Démarrer vLLM sur `127.0.0.1:8000` avec les poids locaux. Commencer sur une carte si le modèle tient. Pour le parallélisme tensoriel sur deux cartes, confirmer que le modèle et la topologie le permettent. Les 20 Go de chaque GPU constituent des budgets distincts. [Parallélisme vLLM](https://docs.vllm.ai/en/stable/serving/parallelism_scaling/)
3. Démarrer LiteLLM sur `127.0.0.1:4000` avec la configuration Linux, un alias local, une clé maître réservée à l’administration et une clé virtuelle par client. Vérifier les routes Chat Completions et Messages avec et sans authentification. Contrôler les restrictions et la comptabilité.
4. Lancer Prometheus sur 9090 et Grafana sur 3000, limités à la boucle locale. Adapter la collecte Windows, remplacer les sondes Ollama par les sondes vLLM et vérifier les labels de chaque carte. Provisionner les tableaux et les règles. Garder les métriques administratives de LiteLLM protégées.
5. Configurer OpenCode vers `http://127.0.0.1:4000/v1` et Claude Code vers `http://127.0.0.1:4000`. Restreindre les outils, désactiver les fournisseurs distants et utiliser un profil isolé. Lancer le serveur MCP Python en stdio, avec une seule fonction autorisée pour la première sonde. Vérifier l’appel réel et le résultat. [OpenCode](https://opencode.ai/docs/providers/) · [Claude Code](https://code.claude.com/docs/en/llm-gateway-connect)

## Exemple de configuration à valider

`MODEL_DIR` désigne un répertoire local approuvé. Le budget 0,80, le contexte de 4 096 et la limite de 30 séquences sont des paramètres proposés. Ajuster le nombre de séquences au budget KV et au niveau de concurrence testé. Ajouter le parseur d’outils adapté au modèle avant les essais agentiques. [Options vLLM](https://docs.vllm.ai/en/stable/cli/serve/)

```bash
CUDA_VISIBLE_DEVICES=0,1 HF_HUB_OFFLINE=1 vllm serve "$MODEL_DIR" \
  --host 127.0.0.1 --port 8000 --served-model-name lab-gpu \
  --tensor-parallel-size 2 --max-model-len 4096 --max-num-seqs 30 \
  --gpu-memory-utilization 0.80 --enable-prefix-caching
```

```yaml
model_list:
  - model_name: lab-gpu
    litellm_params:
      model: hosted_vllm/lab-gpu
      api_base: http://127.0.0.1:8000
general_settings:
  master_key: os.environ/LITELLM_MASTER_KEY
litellm_settings:
  telemetry: false
  turn_off_message_logging: true
  require_auth_for_metrics_endpoint: true
```

Adapter les alias autorisés du filtre de passerelle. Vérifier le format des messages et des outils avec le gabarit du modèle. La configuration ci-dessus illustre le routage et requiert les contrôles d’accès de la pile. [Fournisseur vLLM dans LiteLLM](https://docs.litellm.ai/docs/providers/vllm)

## Recette à 30 utilisateurs

Le [protocole détaillé](gpu-qualification-plan.md) définit les paliers 1, 5, 10, 20 puis 30. Autoriser chaque progression après contrôle de la RAM, des deux GPU et des objectifs. Utiliser une identité distincte par utilisateur et une requête active par clé. Séparer le préchauffage, les essais de capacité et les refus IAM. Répéter avec et sans cache de préfixes à contexte et modèle constants.

| Critère | Objectif proposé à confirmer avec les encadrants |
|---|---|
| Fiabilité | Au moins 95 % de flux complets et aucune fuite de données |
| Qualité | Au moins 95 % de réponses conformes au scénario déterministe |
| Réactivité | TTFT médian ≤ 5 s et latence P95 ≤ 30 s |
| Ressources | RAM libre ≥ 4 Gio, occupation KV sous 90 % en régime soutenu et aucun dépassement du budget GPU |
| Débit | Relever le débit global et individuel, puis fixer un minimum après mesure du premier palier |
| Contrôle d’accès | Refus des identités invalides et des modèles interdits, isolation des quotas et révocation confirmée |

Mesurer l’occupation KV, la file, les requêtes actives, les préemptions, le débit et les latences. Comparer les compteurs d’attente du moteur aux temps client. Documenter les tailles d’échantillon et les erreurs par palier. Le client de charge ne surveille que le premier GPU. Un relevé indépendant des deux cartes est requis. [Métriques vLLM](https://docs.vllm.ai/en/stable/usage/metrics/)

Suspendre en cas de saturation, d’erreur CUDA, de pression mémoire ou de perte de qualité. Conserver les mesures partielles. Révoquer les clés, arrêter les services de test et libérer les ressources. Aucun niveau de concurrence n’est validé à ce stade sur Ubuntu.
