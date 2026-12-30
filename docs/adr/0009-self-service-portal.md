# ADR 0009 — Portail Self-Service AI

Décision validée pour le MVP simulé dans [l’issue #21](https://github.com/farah-ben-harb/localvibecoding/issues/21). La connexion réelle nécessite une validation distincte.

## Contexte et options

Les [ADR 0001](0001-litellm-windows-dpapi.md), [0002](0002-postgresql-windows.md), [0003](0003-litellm-agents.md) et [0006](0006-local-observability.md) fixent les frontières du laboratoire. Le Dell partage sa mémoire entre le proxy et Ollama. Une application monopage compilée imposerait un second outillage. Une passerelle supplémentaire sur le chemin d’inférence augmenterait la surface d’attaque. Une lecture des tables LiteLLM couplerait le portail aux migrations internes.

## Décision

FastAPI sert l’interface et les API sur la même origine. HTML, CSS et JavaScript natifs, sans dépendance distante. Python 3.12 et verrou indépendant. Un processus sur 127.0.0.1:8765 et SQLite pour la démonstration. Un adaptateur simulé persiste ses propres compteurs et empreintes. Le portail conserve les alias et les propriétaires. Un compte étudiant possède au maximum une clé utilisable par les deux agents. L’identité stable porte les limites.

Pour l’hébergement partagé, prévoir PostgreSQL dédié, verrouillage par identité, reverse proxy HTTPS et OIDC après accord de l’école. Les agents communiquent directement avec LiteLLM. L’administration du gateway reste côté serveur. Les statistiques individuelles nécessitent une API filtrée par identité. Les métriques Prometheus sont globales.

## Architecture

```mermaid
flowchart LR
  B[Navigateur] -->|Même origine| P[FastAPI + interface]
  P --> D[(SQLite portail)]
  P --> M[Simulateur LiteLLM]
  M --> S[(État simulé)]
  P -.->|Après validation| G[LiteLLM]
  P -.->|Cible| I[OIDC institutionnel]
  P -.->|Cible| DB[(PostgreSQL dédié)]
  A[Claude Code / OpenCode] -.->|Clé étudiante| G
  G --> O[Ollama local]
  G --> L[(PostgreSQL LiteLLM)]
  E[Exporteur] -->|Collecte| R[Prometheus]
  F[Grafana] --> R
  P -.->|Agrégats globaux| R
```

Les flèches en pointillé indiquent les intégrations futures. Le portail de démonstration utilise uniquement les deux bases locales et le simulateur.

## Parcours étudiant

```mermaid
sequenceDiagram
  actor E as Étudiant
  participant P as Portail
  participant D as SQLite
  participant G as Simulateur LiteLLM
  E->>P: Connexion de démonstration
  P->>D: Vérifier identité et ouvrir session
  P-->>E: Catalogue, quotas et historique
  E->>P: Choisir agent et modèle
  P->>D: Vérifier droits, propriétaire et opération
  alt Renouvellement
    P->>G: Révoquer alias précédent
    G-->>P: Confirmation
  end
  P->>G: Créer pour identité stable
  alt Réponse confirmée
    P->>D: Enregistrer alias, droits et expiration
    P-->>E: Secret affiché une seule fois
    E->>P: Sélectionner la même clé pour chaque agent
    P-->>E: Instructions sans secret
    E->>P: Tester la connexion
    P->>G: Vérifier les modèles de l’alias
    P-->>E: Résultat simulé
    E->>P: Consulter consommation ou révoquer
  else Réponse incertaine
    P->>D: Bloquer les émissions
    P-->>E: Demander une vérification
  end
```

## Conséquences et validation

Le mode simulé reste autonome. La mise en service réelle dépend de la preuve des quotas partagés, du contrôle des alias et de la disponibilité des agrégats. Les tests de contrat sont dans [portal/tests](../../portal/tests). Le [filtre](../../scripts/gateway.py) reste sous contrôle de la propriétaire.
