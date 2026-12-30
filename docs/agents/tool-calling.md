# Vérification des outils

Le filtre transmet les requêtes OpenAI sur `/v1/chat/completions` et Anthropic sur `/v1/messages`. Les deux routes utilisent le contrôle d’accès LiteLLM, les quotas et les alias existants. La passerelle accepte les blocs textuels et les outils de type fonction. Elle refuse les substitutions de fournisseur et les contenus multimédias. Les champs auxiliaires de Claude Code sont normalisés avant transmission.

```powershell
.venv\Scripts\python.exe scripts/probe_agents.py opencode
.venv\Scripts\python.exe scripts/probe_agents.py claude-code
.venv\Scripts\python.exe scripts/probe_agents.py quota
```

Lancer séparément les commandes. Les sondes par profil vérifient l’authentification, les restrictions, le flux et la demande d’outil. Le seul outil de la sonde renvoie la constante 37. Le script la transmet au modèle uniquement si celui-ci demande réellement `get_number`. La sonde de quota a reçu HTTP 429 sur Messages avec une clé temporaire limitée à 1 TPM, ensuite révoquée.

Le 1.7B a d’abord répondu sans outil. Une formulation explicite a produit un appel et le retour 37 a été intégré correctement. Le 4B a reçu HTTP 200 avec la définition d’outil mais n’a émis aucun bloc `tool_use`. Le cycle de retour Anthropic reste donc non validé. Les deux flux ont atteint leur marqueur de fin.

Les modèles annoncent le support des outils. Le contexte effectif observé est de 4096 tokens pour les deux. La passerelle plafonne les sorties à 256 tokens. Le support annoncé ne garantit pas la sélection correcte d’un outil. Le 1.7B annonce la désactivation du thinking, tandis que le 4B expose uniquement le niveau actif. Des marqueurs de raisonnement ont persisté dans les réponses malgré les paramètres de désactivation.

La [phase 5 bis](../phase5-validation.md#phase-5-bis--28-décembre-2026) a validé le cycle Anthropic avec le 1.7B et les outils MCP des deux clients. Le résultat initial du 4B reste celui décrit ci-dessus.

## Cas Desktop

Le [test Desktop](claude-desktop.md#code-et-mcp-en-lecture-seule) illustre la différence entre découverte, appel et exécution. Le connecteur affichait un outil, mais l’adaptateur a dû fournir son schéma local lorsqu’il manquait dans la requête. Seul un bloc `tool_use` validé, suivi d’une autorisation, d’un événement MCP et du `tool_result` correspondant, permet de conclure à l’exécution. Le JSON textuel reçu pendant les deux essais de lecture reste une réponse ordinaire.
