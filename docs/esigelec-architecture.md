# Architecture institutionnelle proposée

Le [laboratoire Windows](architecture.md) et la [recette CPU Ubuntu](portal-e2e-ubuntu.md)
sont les références historiques. Ce schéma décrit le profil à qualifier sur la
machine 5. Les valeurs d'adresse, les autorisations et le modèle dépendent de
l'inventaire et de l'accord de l'école.

## Vue logique

```mermaid
flowchart LR
  B[Navigateur] -->|Session HTTPS| P[FastAPI]
  B <-->|Authentification| I[Identité institutionnelle]
  P -->|Code et vérification| I
  P -->|Rôles, sessions, audit| D[(SQLite)]
  P -->|Secret de service| A[Canal administratif]
  A -->|Identité stable et clé maître| L[LiteLLM]
  C[Claude Code CLI] -->|Messages et clé virtuelle| E[Relais agents]
  O[OpenCode expérimental] -->|Chat Completions et même clé| E
  C -->|stdio| M[MCP local en lecture seule]
  E -->|Contrat filtré| L
  L -->|Admission par identité| R[(Redis TLS et AOF)]
  L -->|Droits et activité| G[(PostgreSQL)]
  L -->|Inférence locale| V[vLLM]
  V -->|Flux SSE| L
  L -->|Agrégats via le canal privé| A
  A -->|Consommation par identité| P
```

Le navigateur reçoit le secret virtuel une seule fois. L'assistant produit
des instructions sans secret. La session du portail et la clé d'inférence
ont des durées et des mécanismes de révocation distincts. L'administrateur
gère les rôles et les quotas par le portail. L'identité stable de l'étudiant
reste la référence après rotation. Les compteurs de coordination et les
agrégats de consommation ont des usages distincts.

## Vue physique

```mermaid
flowchart TB
  subgraph Campus
    U[Postes étudiants]
    T[Poste de gestion]
    I[Service OIDC]
  end
  subgraph Serveur["Machine 5 • Ubuntu à confirmer"]
    N[Nginx • TCP 443 • deux DNS]
    subgraph Local["Boucle locale et comptes distincts"]
      P[Portail 8766] --> A[Administration 4102]
      A --> W[Worker 4101]
      E[Agents 4103] --> W
      W --> DB[(PG 55433)]
      W --> R[(Redis 46379)]
      W --> V[vLLM 8000]
      H[Sondes 9111] --> R
      H --> DB
      S[Prometheus 9090] --> H
      S --> E
      S --> V
      G[Grafana 3000] --> S
    end
    N --> P
    N --> E
    V --> GPU[GPU réservés]
  end
  U -->|HTTPS| N
  T -->|HTTPS et réseau de gestion| N
  U -->|Authentification| I
  P -->|HTTPS autorisé| I
```

| Service | Écoute proposée | Protocole et autorisation |
| --- | --- | --- |
| Nginx | IPv4 de service, TCP 443 | TLS 1.2 ou 1.3, deux noms distincts. Administration du portail depuis le réseau de gestion avec RBAC. |
| Portail | 127.0.0.1:8766 | HTTPS privé, Nginx avec CA et nom vérifiés. SQLite local au compte lvportal. |
| Administration | 127.0.0.1:4102 | HTTPS privé, secret de service et méthodes autorisées. Seul le portail appelle ce relais. |
| Agents | 127.0.0.1:4103 | HTTP local, Nginx. GET /v1/models, POST /v1/messages, POST /v1/chat/completions. |
| Worker | 127.0.0.1:4101 | HTTP privé avec preuve de canal. Contrôle du modèle, des droits et des quotas. |
| PostgreSQL | 127.0.0.1:55433 | SCRAM, rôle portal_app dédié. Administration par socket Unix privée. |
| Redis | 127.0.0.1:46379 | TLS, authentification, ACL, AOF et noeviction. Coordination et sondes. |
| vLLM | 127.0.0.1:8000 | API locale, secret dédié au worker. Sondes et collecte de métriques privées. |
| Collecteurs | 127.0.0.1:9110 et 9111 | HTTP, Prometheus uniquement. |
| Prometheus et Grafana | 127.0.0.1:9090 et 3000 | Accès local de gestion, Grafana authentifié. Provisionnement séparé. |
| OIDC | HTTPS sortant 443 | Émetteur approuvé, validation de la chaîne, code, PKCE et signature. |
| MCP | stdio sur poste utilisateur | Outil explicitement autorisé, périmètre en lecture seule. |

Sur le nom agents, l'exception de requête `?beta=true` est limitée à
Messages. Prévoir un pare-feu d'hôte et une politique de sortie. Filtrer
les comptes locaux étudiants et les flux IPv6. Le réseau de gestion
doit contrôler l'accès aux tableaux. Les secrets sont injectés par service.

## Parcours étudiant et fin de session

```mermaid
sequenceDiagram
    actor S as Étudiant
    participant P as Portail via Nginx
    participant I as OIDC
    participant A as Administration privée
    participant E as Entrée agents
    participant L as LiteLLM
    participant R as Redis
    participant V as vLLM
    S->>P: Démarrer la connexion
    P-->>S: Redirection avec PKCE
    S->>I: Authentification
    I-->>S: Code à usage unique
    S->>P: Retour avec code et state
    P->>I: Échanger le code et vérifier la signature
    P->>P: Associer le sujet et le rôle local
    P-->>S: Session sécurisée
    S->>P: Demander une clé avec CSRF
    P->>A: Vérifier les droits et la propriété
    A->>L: Synchroniser l'identité et émettre la clé
    L-->>P: Clé temporaire via le canal privé
    P-->>S: Affichage unique
    S->>E: Requête avec clé virtuelle
    E->>L: Requête validée
    L->>R: Vérifier coordination et plafonds
    alt Coordination perdue ou quota dépassé
        L-->>S: HTTP 503 ou 429 via le relais
    else Admission
        L->>V: Génération locale
        V-->>S: Flux SSE via LiteLLM et Nginx
        L->>L: Enregistrer l'usage dans PostgreSQL
    end
    S->>P: Consulter la consommation
    P->>A: Lire les agrégats de l'identité
    S->>P: Renouveler ou révoquer
    P->>A: Révoquer et vérifier l'ancienne clé
    opt Renouvellement confirmé
        A->>L: Émettre une seule nouvelle clé
    end
    S->>P: Déconnexion
    P->>P: Fermer la session locale
```

Voir [l'installation](ubuntu-deployment.md), [les contrôles HTTPS](portal-https.md),
[les contrats HTTP](portal-litellm-client.md) et [l'exploitation](portal-observability.md).
