# Architecture MCP

Le [serveur](../mcp_servers/server.py) utilise le SDK officiel Python 2.3.0 et son API `Server` avec `stdio_server`. Le client lance un processus par session. Les messages JSON-RPC passent par les flux standard. Le serveur ne crée aucun port d’écoute. [SDK Python](https://py.sdk.modelcontextprotocol.io/v2/) · [Transport stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)

## Séquence

```mermaid
sequenceDiagram
    participant A as Agent
    participant S as MCP local
    participant L as LiteLLM
    participant O as Ollama
    participant G as GitHub REST
    A->>S: initialize puis tools/list sur stdio
    S-->>A: Schéma de l’outil autorisé
    A->>L: Consigne et outil avec clé virtuelle
    L->>O: Inférence Qwen3 1.7B
    O-->>L: Appel structuré
    L-->>A: Nom et arguments
    A->>S: tools/call sur stdio
    S->>S: Contrôle du périmètre et des paramètres
    alt Document approuvé
        S->>S: Vérification du chemin et de l’empreinte
    else Métadonnées GitHub
        S->>G: GET HTTPS vers le dépôt autorisé
        G-->>S: Réponse REST
        S->>S: Sélection et validation des champs
    else Demande interdite
        S->>S: Refus sans accès externe
    end
    S-->>A: Données bornées ou code de refus
    A->>L: Résultat de l’outil
    L->>O: Inférence locale
    O-->>L: Réponse finale
    L-->>A: Réponse du modèle
```

Le [lanceur](../scripts/mcp_agents.py) crée une configuration temporaire depuis les profils existants. OpenCode utilise ACP sur stdio pour ouvrir une session privée et attendre la découverte MCP. Claude Code utilise `--strict-mcp-config`. La passerelle reçoit les requêtes OpenAI ou Anthropic sur `127.0.0.1:4000`, puis transmet à Ollama sur `127.0.0.1:11434`. PostgreSQL sur `127.0.0.1:5432` conserve les compteurs. [OpenCode ACP](https://opencode.ai/docs/cli/acp/) · [Claude Code MCP](https://code.claude.com/docs/en/mcp)

## Contrats des outils

Les schémas JSON d’entrée et de sortie sont générés à partir des modèles Pydantic. Les réponses réussies contiennent un objet structuré et sa représentation textuelle. Un refus produit `isError` avec un code fixe. Les arguments supplémentaires sont rejetés.

| Outil | Entrée | Sortie |
|---|---|---|
| `get_project_summary` | Objet vide | Projet, modèle, passerelle, liste des fiches, révision |
| `read_project_documentation` | `path` | Nom, texte approuvé, révision |
| `get_repository_info` | `repository` facultatif | Dépôt, visibilité, éléments ouverts, étoiles, forks |
| `list_github_issues` | `repository`, `state`, `limit` facultatifs | Numéros, états, dates de mise à jour des issues |
| `get_issue_details` | `number`, `repository` facultatif | Métadonnées de l’issue, nombre de commentaires, verrouillage |
| `list_pull_requests` | `repository`, `state`, `limit` facultatifs | Numéros, états, dates de mise à jour des PR |
| `get_pull_request_details` | `number`, `repository` facultatif | Métadonnées, commentaires, verrouillage, brouillon, fusion, fichiers et commits |

La révision est le préfixe de huit caractères de l’empreinte SHA-256 du document, après normalisation des fins de ligne. Le résumé utilise la révision de `overview.md`. Le [guide d’utilisation](mcp-installation.md) explique la sélection d’un outil par session.
