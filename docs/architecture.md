# Architecture du laboratoire

## Déploiement actuel

### Composants sous Windows

```mermaid
flowchart LR
    OC[OpenCode] -->|Chat Completions| L[LiteLLM]
    CC[Claude Code] -->|Messages| L
    L -->|HTTP 11434| O[Ollama]
    O --> Q[Qwen3 local]
    L -->|Prisma 5432| P[(PostgreSQL)]
    OC -->|stdio| M[MCP]
    CC -->|stdio| M
    M --> D[Documents approuvés]
    M -.->|HTTPS 443| GH[GitHub REST]
    L -->|Compteurs filtrés| E[Exporteur]
    M -->|Événements| E
    PR[Prometheus] -->|Collecte| E
    G[Grafana] -->|PromQL| PR
```

Les services écoutent sur `127.0.0.1`. Les clients ouvrent des processus MCP par session. Les accès GitHub sont facultatifs et limités aux métadonnées publiques autorisées. Les runners GitHub Actions exécutent des tests avec des données fictives, indépendamment du poste.

| Port | Composant | Protocole et accès |
|---|---|---|
| 11434 | Ollama | HTTP local, modèle chargé à la demande |
| 4000 | LiteLLM | HTTP et SSE, clé virtuelle pour l’inférence |
| 4001 | Adaptateur Desktop Chat local | Texte via Messages, profil actif sur le poste qualifié |
| 4002 | Adaptateur Desktop Code expérimental | Outils contrôlés via Messages, profil inactif et port fermé après les essais |
| 5432 | PostgreSQL | Protocole PostgreSQL, SCRAM-SHA-256 |
| 9108 | Exporteur | HTTP, compteurs techniques sans clé |
| 9090 | Prometheus | HTTP, requêtes PromQL et alertes |
| 3000 | Grafana | HTTP, authentification obligatoire |
| 10000 observé | Plugin Prometheus de Grafana | Communication interne sur la boucle locale |
| Aucun port entrant | MCP | JSON-RPC sur stdio, HTTPS sortant facultatif |

Le client de vérification contacte LiteLLM 1.115.0 via Uvicorn sur `http://127.0.0.1:4000/v1`. Le proxy appelle `http://127.0.0.1:11434/api/chat` via le fournisseur `ollama_chat`. Ollama charge les modèles locaux à la demande.

| Alias | Modèle Ollama | Rôle |
|---|---|---|
| `local-qwen-1.7b` | `qwen3:1.7b` | Principal |
| `local-qwen-4b` | `qwen3:4b` | Secondaire |

La configuration YAML gère les routes. LiteLLM lit `DATABASE_URL` au démarrage et utilise Prisma pour accéder à PostgreSQL 17.12 sur `127.0.0.1:5432`. La base `litellm` conserve les identités, les restrictions et les compteurs d’usage. Le compte `litellm_app` possède cette seule base. Le serveur charge ses secrets depuis DPAPI.

Les profils OpenCode et Claude Code disposent chacun d’une clé virtuelle et d’un seul alias autorisé. Le filtre réserve les routes de création et de révocation à la clé maître. La [procédure IAM](iam-and-virtual-keys.md) décrit les limites et la rotation.

Les [adaptateurs Desktop](agents/claude-desktop.md) sont propres au poste de qualification. Ils traduisent l’identifiant du sélecteur en `local-qwen-1.7b` et transmettent les requêtes à LiteLLM sur 4000. Le client Code lance le serveur MCP en stdio. Le modèle propose un appel, le client contrôle la permission et le serveur exécute l’outil. Les deux ports Desktop sont distincts du portail.

### Séquence d’inférence

```mermaid
sequenceDiagram
    participant C as Client
    participant G as LiteLLM
    participant P as PostgreSQL
    participant O as Ollama
    participant E as Exporteur
    C->>G: Requête avec clé virtuelle
    G->>G: Filtrer la route, le modèle et les options
    G->>P: Lire les droits si nécessaires
    alt Requête refusée
        G-->>C: HTTP 401, 403 ou 429
    else Requête admise
        G->>O: Chat local
        O-->>G: Fragments et usage
        G-->>C: Flux SSE
        G->>P: Comptabiliser l’usage
    end
    G->>E: Métadonnées locales et compteurs filtrés
```

Le [diagramme MCP](mcp-architecture.md#séquence) décrit les appels d’outils. La [séquence de démarrage](operations-runbook.md) couvre les contrôles de disponibilité.

## Clients de phase 5

OpenCode utilise `POST /v1/chat/completions` avec le 1.7B. Claude Code utilise `POST /v1/messages` avec le 4B. Le filtre vérifie les alias et les formats, puis LiteLLM applique l’authentification et les quotas. Les deux flux rejoignent Ollama. Le contrôle de consommation lit les agrégats PostgreSQL par alias et fenêtre d’exécution.

Le banc de test crée un espace de travail et un profil client distincts par scénario. Le vérificateur interprète un sous-ensemble arithmétique limité de Python. Les commandes de test et les fichiers réels du projet restent hors de portée des outils des agents.

### Qualification de phase 5 bis

Les deux clients utilisent temporairement `local-qwen-1.7b` via leurs routes habituelles. Le serveur MCP de test communique par entrée et sortie standard dans le répertoire du scénario. Il permet uniquement les opérations déclarées sur `sample.py` et les assertions du banc. La passerelle mesure le premier fragment de réponse et la durée du flux. Le [diagnostic](agents/troubleshooting.md) décrit les limites de ces mesures.

### Banc comparatif de phase 6

Le [lanceur](../benchmarks/agents/benchmark_runner.py) crée une identité temporaire par tentative pour le même alias 1.7B. Les clients utilisent leurs protocoles respectifs et un serveur MCP local par scénario. Le [vérificateur](../benchmarks/agents/evaluator.py) relit les fichiers et les traces. Les métriques du proxy, les compteurs PostgreSQL et les mesures de la machine alimentent les exports du [banc](../benchmarks/agents/README.md). Les profils et les contenus restent dans `.gateway/phase6/`.

### Serveur MCP de phase 7

Le serveur Python utilise stdio pour les sept outils en lecture seule. Les agents exposent un outil par session. Les lectures documentaires sont limitées aux fiches approuvées. Le seul accès externe prévu est une requête HTTPS du serveur MCP vers GitHub pour les métadonnées autorisées. L’inférence reste sur LiteLLM et Ollama en boucle locale. Voir le [diagramme de séquence](mcp-architecture.md#séquence) et les [contrôles](mcp-security.md).

### Observabilité de phase 8

L’exporteur Python sur `127.0.0.1:9108` agrège les événements techniques de LiteLLM et du serveur MCP, les compteurs de tokens et les mesures matérielles. Prometheus sur `127.0.0.1:9090` interroge l’exporteur et sa propre instance toutes les 30 secondes. Grafana OSS sur `127.0.0.1:3000` lit Prometheus. Le [schéma de collecte](observability-architecture.md) décrit les frontières d’accès et la persistance.

### Charge et résilience de phase 9

Le [générateur](../benchmarks/load/load_runner.py) crée une tâche asynchrone par identité virtuelle et envoie les requêtes à LiteLLM en streaming. Les sondes du poste complètent les métriques Prometheus. Les [tests IAM](hardening-checklist.md) utilisent des clés distinctes. Les [exercices de résilience](resilience-testing.md) utilisent une instance Ollama temporaire sur 11435 et un cluster PostgreSQL indépendant sur 55432 pour l’essai de restauration. Ces deux ports sont réservés aux exercices.

## Architecture cible sur serveur GPU

Le [rapport de préparation](esigelec-final-report.md) précise les preuves de la version candidate. Le profil de qualification retenu utilise SQLite pour le portail à processus unique, PostgreSQL pour LiteLLM et Redis pour la coordination. La cible vLLM exige encore une validation matérielle.

Le [profil institutionnel](esigelec-architecture.md) précise les frontières HTTPS, les rôles, la coordination et les flux de la machine 5. Les schémas ci-dessous conservent le plan GPU historique.

Le [guide de transfert](gpu-deployment-guide.md) propose vLLM sous Ubuntu, avec une ou deux cartes selon le modèle. La qualification du serveur et les objectifs à 30 utilisateurs restent à confirmer.

## Vue logique

```mermaid
flowchart LR
    A[Agents IA / harness] --> G[LiteLLM gateway]
    G --> O[Ollama]
    G -. optionnel .-> V[vLLM]
    O --> M[LLM local]
    V --> M
    A --> X[MCP servers]
    G --> P[(PostgreSQL)]
    G --> E[Exporteur local]
    X --> E
    PR[Prometheus] --> E
    GR[Grafana] --> PR
```

## Composants

### Agents et harness

Les agents de programmation orchestrent les tâches, utilisent des outils contrôlés et produisent des traces exploitables. Chaque harness devra préciser son modèle, ses outils, ses permissions, son contexte et ses critères de succès.

### LiteLLM

LiteLLM est la façade API locale et le point de contrôle commun. Il devra fournir le routage, la normalisation des appels, les limites, les journaux techniques et, si nécessaire, les politiques par agent. Son écoute par défaut doit rester limitée à `127.0.0.1`.

### Ollama et vLLM

Ollama est le backend prioritaire pour les essais locaux légers. vLLM est une option future pour un environnement GPU/mémoire plus adapté ; il n'est pas présumé viable sur la machine inventoriée sans validation spécifique. Les modèles restent des dépendances explicites et ne sont pas téléchargés par défaut.

### LLM local

Les modèles open-weight sont sélectionnés selon la VRAM, la RAM, le contexte, la licence, la latence et la qualité sur les tâches visées. Les résultats doivent être reliés à un identifiant de modèle et à un protocole de benchmark versionné.

### PostgreSQL

PostgreSQL pourra stocker les métadonnées d'exécution, les tâches, les évaluations, les traces synthétiques et les résultats structurés. Les prompts ou données sensibles ne doivent pas y être persistés sans politique explicite de rétention et de protection.

### MCP

Les serveurs MCP fourniront des outils spécialisés aux agents. Ils devront appliquer le principe du moindre privilège, limiter les chemins accessibles, valider les entrées et journaliser les opérations importantes. Leur transport et leur exposition seront locaux par défaut.

### Prometheus et Grafana

Prometheus conserve les séries de supervision sur une courte durée. Les benchmarks historiques restent dans leurs répertoires versionnés. Les [requêtes PromQL](monitoring-metrics.md) décrivent les agrégations des trois tableaux de bord.

## Flux de requête cible

1. Un agent soumet une tâche à LiteLLM.
2. LiteLLM applique le routage et les limites vers Ollama ou, plus tard, vLLM.
3. Le backend exécute le modèle local et renvoie la réponse.
4. Les métadonnées utiles sont enregistrées dans PostgreSQL et les métriques dans Prometheus.
5. Grafana affiche les métriques sans exposer de service sur Internet.

## Phase 11 — Portail en démonstration

Le portail FastAPI utilise la boucle locale sur le port 8765, un stockage SQLite autonome et un simulateur HTTP. L’[ADR 0009](adr/0009-self-service-portal.md) décrit le parcours étudiant et la cible d’intégration. Les clients conserveront leur accès direct à LiteLLM après qualification. Le [guide de déploiement](portal-deployment.md) présente les prérequis du mode partagé.

## Phase 11 bis — Qualification isolée

La [recette administrative](portal-admin-recipe-report.md) utilise des instances temporaires sur la boucle locale. Le [scénario de quotas](portal-quota-validation.md) ajoute sur option deux routes de test et un fournisseur déterministe. Les essais Windows ont été interrompus au seuil mémoire. La [qualification Ubuntu](portal-quota-ci.md) a confirmé le cumul après rotation et détecté la perte des compteurs RPM et TPM au redémarrage du proxy.

## Phase 11 ter — Coordination des quotas sur Ubuntu

Le [rapport de qualification](portal-redis-validation.md) décrit le périmètre de la recette CI. Les deux workers partagent les compteurs d’identité et de clé. Le proxy vérifie la coordination avant de transmettre les demandes de génération. Le journal AOF reste dans le répertoire privé de l’exécution.

```mermaid
flowchart LR
    A[Clients HTTP de test] --> I[Entrée agents 4103]
    S[Portail HTTPS 8766] --> M[Administration HTTPS 4102]
    M --> W1[LiteLLM 4101]
    I --> W1
    I --> W2[LiteLLM 4104]
    W1 --> R[Redis TLS 46379]
    W2 --> R
    R --> J[Journal AOF]
    W1 --> P[PostgreSQL 55433]
    W2 --> P
    W1 --> F[Fournisseur déterministe 11436]
    W2 --> F
```

Le [choix d’architecture](adr/0013-portal-redis-coordination.md) encadre la récupération des compteurs et les conditions de réouverture.

## Phase 11 quater — Profil local du portail connecté

Le [profil local](adr/0014-portal-local-runtime.md) partage le contrôle d’admission entre la recette Ubuntu et le worker d’exploitation. L’identité de l’étudiant reste la référence commune pour les quotas, les clés et les statistiques.

```mermaid
flowchart LR
    S[Étudiant] --> P[Portail HTTPS 8766]
    P --> D[(SQLite de recette)]
    P --> A[Administration privée 4102]
    C[Claude Code] --> E[Entrée agents 4103]
    O[OpenCode] --> E
    A --> W[Worker LiteLLM 4101]
    E --> W
    W --> R[(Redis TLS 46379)]
    W --> B[(PostgreSQL 55433)]
    W --> Q[Ollama local 11434]
```

Le [rapport de recette](portal-e2e-validation.md) précise les contrôles exécutés et les étapes encore suspendues.

### Recette Ubuntu isolée

Le [workflow CPU](portal-e2e-ubuntu.md) démarre les services dans un espace réseau distinct, après vérification des binaires et du manifeste. L’étudiant utilise la même clé virtuelle dans deux processus séquentiels. Les profils des agents sont temporaires. Le registre de consommation de LiteLLM est lu via le canal administratif privé du portail.

```mermaid
sequenceDiagram
    participant E as Étudiant de recette
    participant P as Portail
    participant A as Entrée agents
    participant L as LiteLLM
    participant R as Redis TLS
    participant Q as Ollama
    E->>P: Connexion et création
    P->>L: Synchronisation et émission de la clé
    P-->>E: Secret affiché une fois
    loop Claude Code puis OpenCode
        E->>P: Vérification et configuration
        E->>A: Requête avec la même clé
        A->>L: Route textuelle autorisée
        L->>R: Admission par identité
        L->>Q: Génération locale
        Q-->>E: Réponse via LiteLLM et l’entrée agents
    end
    E->>P: Consultation des statistiques
    P->>L: Lecture des agrégats PostgreSQL
    E->>P: Rotation puis révocation
    E->>A: Vérification des titres invalidés
    A-->>E: Refus HTTP 401
```
