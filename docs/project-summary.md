# LocalVibeCoding AI

## Objectif

Le laboratoire permet d’étudier le coût, la qualité et les limites des agents de programmation sur un poste personnel. Les modèles sont exécutés localement. Les accès aux outils, à la passerelle et aux services sont contrôlés et les mesures sont reproductibles.

## Architecture et résultats

La [pile Windows](architecture.md) associe LiteLLM, Ollama, PostgreSQL, OpenCode, Claude Code et un serveur MCP en lecture seule. La supervision regroupe les événements techniques et les ressources du poste. Les tests hébergés vérifient les comportements avec des fixtures. La [recette locale](final-validation.md) teste les vrais services et agents.

- [Sélection du modèle](../benchmarks/models/results/benchmark_report.md) — Sur 12 mesures par modèle, le 1.7B a atteint 15,75 tokens/s en médiane et 50 % de validation. Le 4B a atteint 5,44 tokens/s et 25 % de validation. Les critères automatiques et les réponses tronquées limitent la comparaison.
- [Comparaison des agents](phase6-validation.md) — OpenCode a réussi 13 tâches sur 24, Claude Code 14 sur 24. La différence d’une réussite ne justifie pas un classement général. Les deux agents ont démontré une invocation MCP réelle.
- [Concurrence](phase9-validation.md) — Les 15 demandes à chaud ont réussi. À deux utilisateurs, le débit global a atteint 11,75 tokens/s et le TTFT médian 3,28 s. Le palier à quatre a été suspendu pour préserver la mémoire.
- [Résilience](resilience-testing.md) — Le laboratoire a récupéré après des pannes contrôlées. La copie PostgreSQL a été restaurée sur un cluster vierge avec les mêmes comptages pour les 131 tables.

## Limites et suite

Le GPU de 2 Gio impose un recours important au CPU. Les mesures portent sur des requêtes courtes et un échantillon limité. Les processus du même compte peuvent atteindre les ports locaux. La protection des identités repose sur DPAPI et les restrictions de chaque client. Les permissions, les quotas et l’état des services font partie de la [matrice de traçabilité](requirements-traceability.md).

La version 1.0.0 couvre le laboratoire Windows validé. Le [transfert GPU](gpu-deployment-guide.md) prévoit un environnement Ubuntu avec vLLM et une validation progressive jusqu’à 30 utilisateurs. Les objectifs de performance restent à confirmer.
