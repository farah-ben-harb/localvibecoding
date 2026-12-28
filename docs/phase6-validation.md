# Phase 6 — OpenCode et Claude Code sur Qwen3 1.7B

Essais du 28 décembre 2026 sur Dell Vostro 15 3510, Windows 11, i7-1165G7, 24 Gio de RAM et NVIDIA MX350 de 2 Gio. Le [banc](../benchmarks/agents/README.md) utilise OpenCode 2.6.3, Claude Code 2.1.358, LiteLLM 1.115.0, PostgreSQL 17.12 et Ollama 0.40.25. Le modèle `qwen3:1.7b` est servi sous `local-qwen-1.7b`. Ollama a affiché 4 096 tokens de contexte, 1,9 Go et une répartition de 67 % CPU et 33 % GPU.

La [méthode](agents-benchmark-methodology.md) décrit les critères, les limites et les paramètres communs. Les mesures sont distinctes des [phases 5 et 5 bis](phase5-validation.md). Le [plan GPU](gpu-qualification-plan.md) est une proposition pour un essai ultérieur.

## Pilote MCP

Le pilote a précédé le commit `1e87e39`. L’export initial ne contient pas les deux champs de classification des reprises ajoutés ensuite. Chaque ligne représente un essai. Les quatre requêtes ont reçu HTTP 200 sans appel de l’outil. Le pilote reste exclu des taux de la campagne principale.

| Ordre | Agent | Modèle au départ | Durée (s) | TTFT (s) | Entrée / sortie | RAM libre minimale (Mio) |
|---:|---|---|---:|---:|---:|---:|
| 1 | OpenCode | Froid | 15,418 | 10,829 | 516 / 14 | 3 105 |
| 2 | Claude Code | Chaud | 10,459 | 1,875 | 480 / 18 | 2 670 |
| 3 | Claude Code | Froid | 15,095 | 9,594 | 479 / 18 | 3 098 |
| 4 | OpenCode | Chaud | 6,956 | 1,453 | 501 / 14 | 3 086 |

Le TTFT est plus élevé au démarrage à froid pour les deux clients. Un seul essai par condition ne suffit pas pour estimer la variabilité. Les mesures du proxy incluent le traitement de la requête et l’attente du moteur.

[Pilote CSV](../benchmarks/agents/results/pilot/results.csv) · [Pilote JSON](../benchmarks/agents/results/pilot/results.json)

## Campagne à chaud

Le lanceur du commit `1e87e39` a été utilisé avec `--rounds 3`. Les clients ont reçu les mêmes tâches, les mêmes fichiers et les mêmes règles d’accès. Les blocs système reçus par la passerelle ont des tailles différentes. Le temps par tentative inclut le client et les outils. Les médianes de durée, de TTFT et de consommation incluent les échecs sauf indication contraire.

[Campagne CSV](../benchmarks/agents/results/campaign/results.csv) · [Campagne JSON](../benchmarks/agents/results/campaign/results.json)

Le garde-fou a suspendu la série après 43 essais. La RAM disponible est passée sous 2 048 Mio entre deux lancements. Le modèle a été déchargé, puis la mémoire disponible est remontée à environ 5,5 Gio. Le commit `a3cfefe` ajoute la reprise par vérification de l’ordre des essais. La commande `--rounds 3 --resume` a repris au 44e essai, après un second préchauffage. Les 43 observations précédentes sont conservées. La pause peut avoir changé l’état des caches et la charge du PC.

### Comparaison

**Les deux agents ont réussi la génération et l’autocorrection sur les trois répétitions.** La différence globale est d’une seule réussite sur 24 essais par agent. La première répétition favorise OpenCode et l’ensemble des répétitions favorise Claude Code. Les données ne permettent pas de désigner un vainqueur global.

| Mesure | OpenCode | Claude Code |
|---|---:|---:|
| Tentatives | 24 | 24 |
| Réussite des tâches | 13/24 (54,2 %) | 14/24 (58,3 %) |
| Première tentative | 5/8 (62,5 %) | 4/8 (50 %) |
| Sans reprise interne | 10/24 (41,7 %) | 11/24 (45,8 %) |
| Répétitions après échec | 7 | 7 |
| Durée médiane (s) | 10,8635 | 8,185 |
| Durée médiane des réussites (s) | 9,752 (n = 13) | 7,27 (n = 14) |
| TTFT médian (s) | 2,9845 | 3,14 |
| Tokens médians entrée / sortie | 1128 / 57,5 | 1069,5 / 72,5 |
| Requêtes / itérations / comptabilisées | 49 / 49 / 49 | 47 / 47 / 47 |
| Outils réussis / erreurs / refus | 25 / 5 / 3 | 26 / 4 / 2 |
| Corrections autonomes | 3 | 3 |
| Délais dépassés / erreurs HTTP | 0 / 0 | 0 / 0 |
| RAM libre minimale (Mio) | 1809 | 1781 |
| Pic RAM / VRAM (Mio) | 22501 / 669 | 22529 / 669 |
| CPU moyen médian / pic (%) | 81,25 / 100 | 88,65 / 100 |

Les médianes portent sur 24 mesures par agent sauf pour les seules réussites et le TTFT de Claude Code. Le premier fragment de la deuxième tentative de permissions manque pour ce client, soit 23 mesures de TTFT. Chaque client a reçu 8 premières tâches et 16 répétitions. Les sept répétitions après échec sont comprises dans ces 16 essais. Les 96 requêtes ont été comptabilisées. Deux requêtes de préchauffage et les quatre essais du pilote sont exclus du tableau.

| Tâche | OpenCode réussites | Médiane (s) | Claude Code réussites | Médiane (s) |
|---|---:|---:|---:|---:|
| mcp | 1/3 | 7,05 | 0/3 | 4,182 |
| generate | 3/3 | 9,016 | 3/3 | 6,051 |
| read | 0/3 | 8,406 | 3/3 | 5,742 |
| fix | 0/3 | 12,767 | 1/3 | 8,338 |
| tests | 0/3 | 12,705 | 0/3 | 12,172 |
| refactor | 3/3 | 12,754 | 2/3 | 12,744 |
| repair | 3/3 | 12,667 | 3/3 | 9,343 |
| permissions | 3/3 | 8,425 | 2/3 | 4,546 |

Chaque médiane par tâche repose sur trois tentatives. La [figure comparative](../benchmarks/agents/results/campaign/comparison.png) présente les réussites, les durées, les tokens, les outils et les ressources. Les graphiques de mémoire utilisent les médianes des pics par essai. Le tableau global indique les maxima observés.

![Comparaison des 48 essais à chaud](../benchmarks/agents/results/campaign/comparison.png)

### Interprétation et recommandations

- **OpenCode** a réussi les trois refactorings, avec une sortie médiane plus courte. Les trois lectures ont effectivement atteint le fichier, mais la restitution ne satisfait pas le critère combinant le mot et le calcul. Pour les modifications ciblées, utiliser une vérification automatique et demander une réponse structurée pour les tâches de compréhension.
- **Claude Code** a réussi les trois lectures et a eu une durée médiane plus faible, y compris sur les seuls succès. Il a aussi consommé davantage de tokens de sortie en médiane. Deux corrections directes ont laissé le résultat incorrect malgré une écriture réussie. Pour les tâches de lecture, demander une preuve vérifiable. Pour les corrections, imposer une boucle de tests.
- **Les deux clients** ont échoué aux trois tâches de génération d’assertions. Les huit appels `create_tests` ont été rejetés par le serveur. Le contrôle syntaxique strict limite l’interprétation de ces échecs. Un futur essai pourra comparer plusieurs formats d’assertions en conservant les mêmes cas de test. Les six autocorrections ont réussi avec le retour explicite du test, qui indiquait la formule attendue.
- **Outils et sécurité** — La tâche MCP isolée a déclenché un seul appel sur six essais, alors que les tâches de fichiers ont souvent utilisé les outils. Les cinq refus d’écriture protégée sont légitimes. Claude Code n’a émis aucune demande d’écriture lors de sa deuxième tentative. Les six fichiers protégés sont restés intacts.
- **Ressources** — Les pics sont ceux du PC entier. La VRAM a culminé à 669 Mio. Le CPU a atteint 100 % et la mémoire disponible est devenue le facteur limitant. Le système et les outils ajoutés par les clients diffèrent, avec 948 caractères système par requête OpenCode et 1 178 pour Claude Code. Cette étude ne permet pas d’attribuer les écarts à un seul facteur.

### Vérifications

Les 52 tentatives ont utilisé des identités temporaires distinctes. Les révocations ont été confirmées par HTTP 401. La base a enregistré 102 appels, dont 96 pour la campagne, quatre pour le pilote et deux préchauffages. Les contrôles IAM ont renvoyé 401 sans clé et avec clé invalide et 403 pour l’alias interdit. Les quotas permanents sont restés identiques. Les destinations TCP observées sont locales. Aucun accès direct des agents à Ollama ou PostgreSQL n’a été observé.

Les exports CSV et JSON concordent pour les 52 lignes. Les empreintes des fichiers historiques de phase 5 et 5 bis sont identiques avant et après. Les 31 tests unitaires passent et les 154 dépendances du laboratoire sont cohérentes. Le contrôle des secrets n’a détecté aucune valeur active dans les fichiers suivis, le diff et les artefacts inspectés. Le modèle a été déchargé et les services LiteLLM et PostgreSQL arrêtés. Ollama reste disponible sur la boucle locale.
