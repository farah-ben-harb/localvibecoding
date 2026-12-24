# localvibecoding-lab

Plateforme locale et sécurisée pour expérimenter plusieurs agents IA de programmation avec des LLM open-weight, une passerelle API, des serveurs MCP, du monitoring et des benchmarks reproductibles.

## État du projet

Phase 1 — initialisation du projet.

- dépôt Git local initialisé sur la branche `main` ;
- structure modulaire créée ;
- inventaire matériel et logiciel documenté dans [`docs/hardware-inventory.md`](docs/hardware-inventory.md) ;
- aucune installation, aucun téléchargement de gros modèle et aucun conteneur déployé pendant cette phase.

## Architecture cible

Les agents de programmation appellent une passerelle LiteLLM. LiteLLM route vers Ollama pour les modèles locaux compatibles avec les ressources disponibles, ou vers vLLM dans un scénario futur disposant de ressources GPU adaptées. Les services PostgreSQL, MCP, Prometheus et Grafana restent sur le réseau local de la plateforme.

```text
Agents IA / harness
        |
        v
     LiteLLM
      /   \
     v     v
  Ollama  vLLM (optionnel)
      \   /
       v
    LLM local

PostgreSQL <---- LiteLLM / agents / benchmarks
MCP servers <--- agents, accès local contrôlé
Prometheus -----> métriques
Grafana ---------> visualisation locale
```

Les détails sont dans [`docs/architecture.md`](docs/architecture.md).

## Arborescence

```text
infra/                  Infrastructure et futurs Docker Compose
config/                 Configurations modèles, gateway et agents
benchmarks/models/      Benchmarks des LLM
benchmarks/agents/      Benchmarks des harness
mcp_servers/            Futurs serveurs MCP
monitoring/             Prometheus et Grafana
security/               Hardening et politique de sécurité
scripts/                Automatisation
tests/                  Tests automatisés
docs/                   Architecture, inventaire et roadmap
.github/workflows/      Futures pipelines CI/CD
```

## Règles essentielles

- aucun secret, jeton ou mot de passe dans Git ;
- aucun service exposé publiquement par défaut ; les bindings locaux utilisent `127.0.0.1` ;
- toutes les modifications restent limitées à ce dossier projet ;
- confirmation explicite requise avant une action sensible, destructive, distante ou coûteuse ;
- aucun résultat de benchmark ne doit être inventé ; les conditions d’exécution doivent être enregistrées ;
- les modèles volumineux et les conteneurs ne sont pas téléchargés ou démarrés automatiquement.

Voir [`AGENTS.md`](AGENTS.md) et [`security/SECURITY.md`](security/SECURITY.md).

## Prochaine étape

Après validation de la phase 1, choisir une stratégie d’exécution légère et définir un premier protocole de benchmark reproductible avant tout déploiement.
