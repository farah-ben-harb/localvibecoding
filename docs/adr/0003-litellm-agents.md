# ADR 0003 — LiteLLM comme interface commune

Statut proposé pour validation dans l’[issue #5](https://github.com/farah-ben-harb/localvibecoding/issues/5).

## Contexte et options

Les deux clients utilisent des protocoles distincts. Un accès direct à Ollama simplifierait le chemin réseau mais contournerait les restrictions et le suivi par clé. Deux passerelles séparées multiplieraient les configurations et les services sur un poste à ressources limitées.

## Décision

Conserver LiteLLM 1.115.0 comme point de contrôle commun. Autoriser les formats OpenAI et Anthropic sur la boucle locale avec deux identités distinctes. Les modèles et leurs quotas restent gérés par la passerelle. Les essais utilisent un seul modèle à la fois.

## Conséquences

Les métriques et les contrôles d’accès sont centralisés. La traduction des formats introduit des différences de représentation des outils et du raisonnement. La compatibilité HTTP des deux clients est vérifiée. Le retour d’outil Anthropic reste à valider et les ressources du 4B limitent les essais. Les résultats sont détaillés dans le [rapport de phase 5](../phase5-validation.md).
