# ADR 0012 — Lanceur Linux pour le benchmark des agents

Décision proposée dans [l’issue #27](https://github.com/farah-ben-harb/localvibecoding/issues/27). Le [protocole machine 5](../machine5-agent-benchmark.md) reste soumis à autorisation.

## Contexte

Le banc Windows dépend des Jobs, de DPAPI et d’Ollama. Les clients Linux doivent pouvoir partager les mêmes tâches sans contacter les instances existantes. Un port fixe risquerait de réutiliser un service déjà en écoute. Une clé administrative dans l’environnement du client serait accessible à ses descendants.

## Décision

Conserver le [lanceur Windows](../../benchmarks/agents/benchmark_runner.py) et réutiliser son plan de passage, les profils d’agents, les fixtures, l’évaluateur et les exports. Le [lanceur Linux](../../benchmarks/agents/linux_runner.py) affiche le plan par défaut. Une campagne nécessite une activation explicite, une pile déjà réservée et un espace réseau Linux dédié avec la seule interface de boucle locale.

Le superviseur reçoit l’identité administrative par un tube privé, délivre une identité virtuelle par tentative et la révoque. Un relais local à port configurable présente à chaque client une capacité temporaire distincte. Il vérifie la route, l’alias, les outils et le format avant de transmettre à LiteLLM. Les clients n’obtiennent pas l’identité administrative ni la clé virtuelle amont.

## Conséquences

Le relais ajoute un coût mesurable au trajet client. Relever les latences par couche et conserver la même configuration entre candidats. Le verrou de namespace empêche deux campagnes simultanées. L’échantillonnage des connexions peut manquer des flux courts. La réservation du namespace et les restrictions système restent nécessaires pour isoler les processus.

Les tests hors ligne vérifient le plan, les refus, la révocation, les métriques et les exports. La CI Ubuntu contrôle aussi le verrou et l’arrêt du groupe de processus. L’inventaire réel, les permissions et la compatibilité des versions de vLLM et des agents restent à qualifier sur place.
