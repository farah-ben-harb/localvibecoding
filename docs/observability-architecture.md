# Observabilité locale

La supervision partage le poste Windows avec les modèles. Les trois services de supervision utilisent la boucle locale. Le [guide d’installation](monitoring-installation.md) décrit leur lancement.

```mermaid
flowchart LR
    A[Agents] --> L[LiteLLM 4000]
    A -->|stdio| M[Serveur MCP]
    L --> O[Ollama 11434]
    L --> DB[(PostgreSQL 5432)]
    L -->|Statuts et durées| J[Événements locaux]
    M -->|Outils et résultats| J
    L -->|Compteurs filtrés| T[Instantané de tokens]
    J --> E[Exporteur 9108]
    T --> E
    H[psutil et nvidia-smi] --> E
    E -->|Sondes de disponibilité| L
    E -->|Sondes de disponibilité| O
    E -->|pg_isready| DB
    P[Prometheus 9090] -->|GET /metrics| E
    P --> S[(Séries sur D:)]
    G[Grafana 3000] -->|PromQL| P
    P --> R[Alertes locales]
```

## Frontières de confiance

LiteLLM 1.115.0 autorise la route exacte `GET /metrics` depuis la boucle locale. Son middleware vérifie l’authentification. La sonde administrative lit les métriques natives en mémoire. Le callback expose cinq familles configurées, avec le seul label métier `requested_model`. Les compteurs natifs du proxy couvrent aussi des requêtes administratives.

Toutes les cinq secondes environ, le processus LiteLLM extrait uniquement les deux compteurs de tokens des alias connus. Il remplace atomiquement `.gateway/gateway-tokens.json` si les valeurs changent. L’exporteur compare le PID à celui de `server.json`. Le PID sert au contrôle local et reste absent des séries. Prometheus ne possède ni clé LiteLLM ni accès à la base IAM.

L’exporteur lit les nouvelles lignes de `agent-metrics.jsonl` et `mcp-events.jsonl` dans `.gateway`. Il ignore les événements antérieurs à son démarrage et attend les lignes incomplètes. Le plafond de 1 000 lignes par collecte et la limite de 8 Kio par ligne contiennent le travail. Les lignes surdimensionnées sont ignorées. Une rotation rapide ou un arrêt de l’exporteur peut perdre des événements. Les fichiers d’audit ont leur propre cycle de vie.

Les clients MCP conservent leur transport stdio. Le serveur de phase 7 écrit un événement par invocation. Le compteur regroupe les agents, les sondes et les tests qui utilisent ce serveur. Les bancs de test distincts et les fichiers historiques restent hors collecte.

## Stockage et accès

Prometheus collecte deux cibles toutes les 30 s, avec un délai maximal de 10 s. Le stockage sur D: conserve les blocs pendant 3 jours ou jusqu’à 1 Gio. Le journal de reprise et les blocs en cours peuvent augmenter l’espace occupé. Grafana lit les séries à travers sa source locale et conserve son état SQLite sur D:.

Le superviseur limite les requêtes simultanées de Prometheus à deux et le nombre d’échantillons par requête à un million. Les deux processus Go utilisent deux cœurs logiques au maximum chacun pour leur exécution Go. Les objectifs mémoire de 192 Mio pour Prometheus et 384 Mio pour Grafana sont indicatifs. Le plugin Prometheus de Grafana utilise aussi une écoute interne locale.

Les services sont lancés à la demande. Les alertes s’évaluent pendant l’exécution de Prometheus. Un arrêt de Prometheus interrompt la surveillance. Aucun relais de notification externe n’est configuré.

[Callback LiteLLM](https://docs.litellm.ai/docs/proxy/prometheus) · [Stockage Prometheus](https://prometheus.io/docs/prometheus/latest/storage/) · [Configuration Grafana](https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/)
