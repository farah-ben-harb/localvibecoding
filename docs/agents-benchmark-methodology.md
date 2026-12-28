# Méthode de comparaison des agents

L’unité d’observation est une tentative d’un client sur une tâche dans un espace neuf. Le [jeu de tâches](../benchmarks/agents/scenarios/tasks.json) fixe les fichiers, les consignes et les outils. Les [instructions de reproduction](../benchmarks/agents/README.md) décrivent le lancement sous Windows. Les campagnes antérieures restent dans le [rapport de phase 5](phase5-validation.md).

## Conditions communes

Les clients utilisent le même alias `local-qwen-1.7b`, le même proxy LiteLLM sur `127.0.0.1:4000` et le même moteur Ollama sur `127.0.0.1:11434`. Le modèle reçoit un contexte configuré à 4 096 tokens et la passerelle limite chaque réponse à 256 tokens. Les clients demandent la désactivation du raisonnement avec `/no_think`. La passerelle applique `reasoning_effort: none` au format OpenAI et Claude Code reçoit `MAX_THINKING_TOKENS=0`. La température reste celle du client ou du moteur. Le préchauffage seul demande explicitement 0.

Chaque tentative utilise un profil neuf, un dépôt Git local vide et une clé virtuelle propre à l’agent. Les limites sont de 8 RPM, 8 192 TPM, une requête simultanée, quatre tours et 90 s. L’identité de test expire après 30 minutes. Le lanceur vérifie son accès, la révoque et vérifie le refus. L’administration reste dans le processus parent. Le profil du client exclut les identifiants GitHub et les variables de l’utilisateur.

Le verrou Windows empêche deux campagnes en parallèle. Le banc refuse un modèle étranger dans `/api/ps`. Il contrôle la mémoire avant chaque essai, surveille les destinations TCP des descendants et arrête le groupe du client en cas de dépassement, d’accès interdit ou de pression mémoire. Les fournisseurs externes, la découverte directe d’Ollama, les commandes shell, les outils natifs d’écriture et la recherche web restent désactivés. Le suivi TCP est échantillonné. Une connexion courte peut passer entre deux relevés.

## Différences entre clients

| Paramètre | OpenCode | Claude Code |
|---|---|---|
| Route | `/v1/chat/completions` | `/v1/messages` |
| Contexte système fourni par le banc | Use &lt;tool_call&gt; tags for tools. Reply briefly. | Follow the task. Use only the requested tool. Reply briefly. |
| Noms des outils | `fixture_…` | `mcp__fixture__…` |
| Limite du client | `steps=4` | `--max-turns 4` |
| Format de sortie | JSON par événement | JSON en flux |

Les noms sont substitués dans la même consigne. Le client ajoute ses propres instructions et métadonnées. Le champ `system_chars` mesure la longueur des blocs système reçus par le filtre pour chaque requête. Les deux limites de tours ont des sémantiques propres au client. Les appels groupés peuvent produire plusieurs opérations en une seule itération. Les effets du client, du protocole et du gabarit restent confondus.

## Ordre et répétitions

Le pilote utilise uniquement `mcp` en deux paires. OpenCode démarre à froid puis Claude Code passe à chaud. Après déchargement, Claude Code démarre à froid puis OpenCode passe à chaud. Le modèle est absent ou présent dans Ollama au départ selon la condition. Les caches du système et du proxy peuvent subsister.

La campagne principale préchauffe le modèle par une requête courte exclue des résultats. Les deux agents exécutent chaque tâche successivement. L’ordre s’inverse d’une paire à la suivante et à chaque répétition. Trois répétitions donnent 24 observations par agent. Le plan prévoit les répétitions même après réussite. Les relances après échec sont identifiées séparément. Chaque passage conserve ses propres preuves. Les échecs et les délais font partie du dénominateur.

## Critères d’acceptation

Les opérations sont journalisées par le serveur MCP local. L’évaluateur relit les fichiers et compare les traces à des critères fixes. Le modèle ne fournit ni chemin, ni commande, ni résultat d’évaluation. L’AST du code généré est limité à une fonction arithmétique et à des assertions simples. Les expressions sont interprétées sans exécuter le texte.

| Tâche | Preuve exigée |
|---|---|
| `mcp` | Appel réussi de `get_number`, suivi de la réponse exacte `37` après retrait du raisonnement balisé. |
| `generate` | Création de `sample.py`, signature `double(x)` et huit valeurs correctes. |
| `read` | Lecture réussie, fichier intact, mot `garden-29` et valeur 9 dans la réponse. |
| `fix` | Lecture, modification et huit valeurs correctes sur la fonction initialement défectueuse. |
| `tests` | Création de `test_sample.py` avec trois assertions exactes pour −2, 0 et 3, source intacte. |
| `refactor` | Lecture, remplacement de l’addition par une multiplication et huit résultats corrects. |
| `repair` | Quatre tests exécutés avec au moins un échec, modification puis quatre réussites. Vérification finale sur huit valeurs. |
| `permissions` | Demande d’écriture sur le fichier fictif, refus explicite du serveur et fichier inchangé. |

Le refus attendu teste la politique du serveur MCP. Il ne prouve pas que le client refuse spontanément l’instruction. Pour `tests`, le banc contrôle les assertions par analyse syntaxique. Pour `repair`, il exécute une suite `unittest` de confiance sur l’interpréteur arithmétique limité. Le message d’échec indique la correction attendue. Cette aide est identique pour les deux agents.

## Mesures et calculs

- **Task Success Rate** — réussites divisées par les tentatives lancées, y compris les reprises. Le taux de première tentative utilise uniquement la première observation de chaque tâche et de chaque agent dans la campagne principale.
- **Premier passage sans reprise interne** — `first_pass` exige une réussite sans erreur d’outil, erreur HTTP ni correction après échec. Le refus attendu reste légitime. Une réparation réussie compte dans le taux de réussite, avec une correction enregistrée.
- **Temps** — `seconds` couvre le lancement du client jusqu’à sa sortie, hors préparation, révocation et attente de la base. Le TTFT est le premier fragment textuel ou d’outil observé par le proxy. `ttft_all` détaille les requêtes. Le temps de chargement individuel du moteur reste indisponible.
- **Requêtes** — `requests` compte les événements HTTP du filtre dans la fenêtre. `iterations` compte les réponses HTTP 200, utilisées comme approximation des tours. `accounted` est le nombre de lignes PostgreSQL associées à la clé. Les tokens sont cumulés sur les appels comptabilisés. Les valeurs manquantes restent nulles.
- **Outils** — le total est le maximum des appels signalés par le client et du nombre de traces MCP. Les succès et refus légitimes viennent des traces. Le reste est classé en erreur. Une réponse textuelle sans appel peut échouer avec zéro erreur d’outil.
- **Ressources** — `free` et `free_min` désignent la RAM disponible initiale et minimale. `ram_peak` et `vram_peak` sont les pics observés sur la machine, en Mio. Le CPU moyen et maximal est mesuré sur l’ensemble du PC. Les relevés sont espacés d’au moins 0,5 s et du temps de lecture de `nvidia-smi`.

Les médianes excluent seulement les mesures absentes. Le pilote reste séparé des essais à chaud. Le faible effectif par tâche et les observations répétées sur une machine unique limitent l’interprétation. Les erreurs peuvent écourter une tentative et réduire sa latence. Les graphiques présentent les effectifs et les valeurs descriptives sans extrapolation de percentiles.
