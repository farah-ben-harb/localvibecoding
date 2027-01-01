# ADR 0011 — Rôle des clients et séparation des profils Desktop

Décision validée pour le laboratoire. [Issue #25](https://github.com/farah-ben-harb/localvibecoding/issues/25) · [Qualification Desktop](../agents/claude-desktop.md) · [Comparaison des agents](../phase6-validation.md)

## Contexte

Les clients CLI accèdent à LiteLLM par les routes documentées dans l’[ADR 0003](0003-litellm-agents.md). Le sélecteur Desktop demande un identifiant reconnu, et la requête système complète dépasse le budget du modèle local. Une réduction systématique des outils permet le chat, mais empêche le cycle `tool_use` puis `tool_result`.

## Décision

Claude Code CLI reste l’agent principal. OpenCode reste l’alternative pour les mêmes tâches. Claude Desktop complète ces clients pour les échanges textuels. Le choix du client s’appuie sur les workflows qualifiés et les limites observées, avec un écart de seulement une réussite sur 24 essais par agent en phase 6.

Conserver le profil Chat actif sur 4001. Réserver le profil Code sur 4002 aux qualifications isolées et le désactiver après chaque campagne. Le choix d’un adaptateur par profil maintient les règles de chat lorsque le protocole d’outils évolue. Les deux adaptateurs utilisent le même proxy local, des clés distinctes et un seul modèle autorisé.

## Conséquences

La route de compatibilité Desktop exige une traduction explicite de l’identifiant et un contrôle du modèle réellement facturé. Le cycle MCP a réussi avec un schéma épinglé et une approbation manuelle. Deux réponses JSON sans appel structuré ont échoué au contrôle de lecture. La promotion du profil Code exige une nouvelle qualification des lectures, écritures et tests en espace fictif, avec preuves indépendantes.

Les adaptateurs et les clés restent locaux. Le serveur MCP conserve son [transport stdio](0005-mcp-stdio.md). Les campagnes GPU suivent le [plan de qualification](../gpu-qualification-plan.md) et publient leurs mesures séparément.

## État du candidat v1.1.0-rc.1

Claude Code CLI reste principal. OpenCode est expérimental dans le parcours du portail. [PR #26](https://github.com/farah-ben-harb/localvibecoding/pull/26) · [Preuves et limites](../portal-e2e-ubuntu.md) · [Rapport de synthèse](../esigelec-final-report.md).
