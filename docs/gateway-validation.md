# Validation locale de LiteLLM

Campagne du 24 décembre 2026 sur Dell Vostro 15 3510, Windows 11, i7-1165G7, 24 Gio de RAM et MX350 de 2 Gio. Au contrôle initial, 6 Gio de RAM et 21,3 Gio sur C: étaient disponibles. Le projet utilise `.venv` sur C: avec Python 3.10.3 x64 et LiteLLM Proxy 1.115.0. La résolution Windows a fourni 150 paquets binaires. `uv pip check` a validé leurs dépendances.

La [documentation du proxy](https://docs.litellm.ai/docs/proxy/quick_start) indique Python 3.10 minimum. La [version épinglée](https://pypi.org/project/litellm/1.115.0/) a démarré sous Windows avec Uvicorn. Le [réglage de confidentialité](https://docs.litellm.ai/docs/proxy/logging) est appliqué dans la configuration. Les [clés virtuelles](https://docs.litellm.ai/docs/proxy/virtual_keys) et leur rotation planifiée dépendent de la base de données.

## Contrôle HTTP

Les scripts ont vérifié l’écoute sur 127.0.0.1 uniquement, avec Ollama sur 11434 et LiteLLM sur 4000. Le cycle démarrage, arrêt et redémarrage a réussi. Windows utilise un processus enfant pour l’interpréteur du venv. Le script compare le PID de l’écoute au PID enregistré par le serveur.

| Route | Clé valide | Sans clé | Clé invalide |
|---|---:|---:|---:|
| GET /health/liveliness | — | 200 | — |
| GET /v1/models | 200 | 401 | 401 |
| POST /v1/chat/completions | 200 | 401 | 401 |

Les deux alias figurent dans la liste. La conversation et le flux SSE du 1.7B ont renvoyé HTTP 200. Le flux contenait un fragment visible et le marqueur `[DONE]`. Le contrôle du 4B porte sur sa présence et son alias.

## Latence sur Qwen3 1.7B

`Test-LiteLLM.ps1 --measure` envoie le même message à Ollama et à LiteLLM. Température 0, limite de 16 tokens, streaming désactivé. Le proxy traduit `reasoning_effort=none` en `think=false` et `max_tokens` en `num_predict`. Les réponses et les compteurs de sortie étaient identiques dans les six paires, avec 2 tokens par réponse. Le modèle chargé affichait un contexte de 4096 et une répartition de 67 % CPU et 33 % GPU dans `ollama ps`.

Une paire de préchauffage précède les six paires mesurées. L’ordre alterne. Chaque chronométrage couvre la requête HTTP jusqu’à la lecture complète de la réponse. La colonne moteur reprend `total_duration` d’Ollama en direct, convertie de ns en ms.

| Paire | Direct (ms) | Moteur (ms) | Proxy (ms) | Écart proxy − direct (ms) |
|---|---:|---:|---:|---:|
| 1 | 135,41 | 133,40 | 182,78 | 47,37 |
| 2 | 129,64 | 127,89 | 182,56 | 52,91 |
| 3 | 145,46 | 143,55 | 174,15 | 28,68 |
| 4 | 145,98 | 143,92 | 192,70 | 46,73 |
| 5 | 153,05 | 149,44 | 254,28 | 101,22 |
| 6 | 166,24 | 162,59 | 179,85 | 13,61 |
| Médiane | 145,72 | 143,74 | 182,67 | 47,05 |

Les écarts sont calculés avant arrondi. La médiane des écarts appariés diffère de la différence des médianes (36,95 ms). Les 47,05 ms incluent le coût de la passerelle et la variation entre deux inférences. Le temps moteur derrière le proxy reste indisponible. Ce petit échantillon de réponses courtes limite l’extrapolation aux tâches de programmation.

## Relecture des 24 réponses du benchmark précédent

La revue du [CSV](../benchmarks/models/results/benchmark_results.csv) conserve les scores historiques. Les 15 échecs se répartissent ainsi.

- **1.7B, génération Python (3)** — les réponses s’arrêtent à 256 tokens au milieu du tri. La signature manque aussi des annotations demandées.
- **1.7B, logique (3)** — les réponses de 14 tokens annoncent `FINAL=17` puis 9 moutons. Le rejet correspond à la consigne de première ligne.
- **4B, génération et correction Python (6)** — les réponses atteignent 256 tokens pendant l’explication. La correction évoque la bonne inversion mais omet la fonction complète.
- **4B, logique (3)** — les réponses atteignent 256 tokens. Certaines identifient les 9 survivants dans le texte. Le format exigé manque, ce qui pénalise une réponse partiellement juste.

Les 12 réponses au plafond présentent des indices de troncature ou d’inachèvement. Le CSV historique omet le motif d’arrêt. Les heuristiques peuvent aussi surestimer la qualité. Les trois corrections 1.7B validées atteignent le plafond avant de terminer les cas demandés. Les trois réponses DevOps du 4B passent grâce aux mots-clés malgré des commandes incomplètes. Le score mesure donc la conformité à des critères partiels.
