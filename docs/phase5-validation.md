# Phase 5 — validation préliminaire

Campagne du 24 décembre 2026 sur Windows 11, i7-1165G7, 24 Gio de RAM, NVIDIA MX350 2 Gio. Au diagnostic, la RAM disponible était d’environ 4,6 Gio, le CPU affichait ponctuellement 100 % et la VRAM utilisée était de 0 Mio. Les volumes C: et D: avaient environ 19,7 et 113,7 Gio libres. Les services PostgreSQL 17.12, LiteLLM 1.115.0 et Ollama 0.40.25 écoutaient sur 127.0.0.1. OpenCode 2.6.3 et Claude Code 2.1.358 ont été testés successivement.

## Méthode

Les scripts utilisent les [scénarios](../benchmarks/agents/scenarios.json) et le [fichier de test](../benchmarks/agents/sample.py) dans un répertoire neuf. Le délai mesure l’exécution du client. Les requêtes et statuts proviennent du filtre de la passerelle. Les tokens sont les compteurs d’entrée et de sortie de LiteLLM. Le prompt système est mesuré en caractères, indépendamment du contexte total.

La campagne OpenCode retenue utilise un titre fixe et supprime la permission de lecture pour les tâches sans fichier. Les premiers essais ont reçu 429 malgré la hausse du plafond TPM. Les cinq essais finaux ont réussi au niveau HTTP. Le décalage d’écriture des compteurs a été corrigé par rapprochement des horodatages du filtre et de PostgreSQL. Pour la génération, 449/239 tokens ont été enregistrés après le premier relevé. Pour la lecture, 691/22 correspondent à la requête concernée. La correction totalise 690/35 et 758/23. Les scripts interrogent désormais la fenêtre temporelle de chaque scénario.

Le vérificateur sépare le texte final après `</think>` et interprète uniquement les opérations arithmétiques autorisées. Il utilise quatre assertions pour la fonction et contrôle les trois assertions attendues pour la génération de tests. Les sorties de l’agent restent intactes. L’autocorrection est un essai guidé par un échec connu, suivi d’un contrôle automatique. Une boucle autonome de correction après exécution reste à valider.

## Résultats

| Client | Scénario | Verdict | Durée (s) | Requêtes | Entrée / sortie | Outils / erreurs | Assertions | Erreurs HTTP |
|---|---|---|---:|---:|---:|---:|---|---|
| OpenCode | Génération | Réussi | 19,88 | 1 | 449 / 239 | 0 / 0 | 4/4 | Aucune |
| OpenCode | Lecture | Échec | 9,40 | 1 | 691 / 22 | 0 / 0 | — | Aucune |
| OpenCode | Correction | Échec | 9,68 | 2 | 1 448 / 58 | 1 / 0 | 0/4 | Aucune |
| OpenCode | Tests | Échec | 11,79 | 1 | 448 / 92 | 0 / 0 | Format refusé | Aucune |
| OpenCode | Autocorrection guidée | Réussi | 7,32 | 1 | 463 / 34 | 0 / 0 | 4/4 | Aucune |
| Claude Code | Génération | Délai dépassé | 150,49 | 3 | 5 238 / 519 | 0 / 0 | — | Aucune |
| Claude Code | Lecture | Délai dépassé | 90,31 | 2 | 3 588 / 261 | 0 / 0 | — | Aucune |
| Claude Code | Correction | Délai dépassé | 90,43 | 1 | 1 200 / 256 | 0 / 0 | — | Aucune |
| Claude Code | Tests | Délai dépassé | 90,13 | 2 | 3 077 / 328 | 0 / 0 | — | Aucune |
| Claude Code | Autocorrection guidée | Délai dépassé | 90,14 | 2 | 3 095 / 293 | 0 / 0 | — | Aucune |

Un tiret indique une vérification inapplicable ou sans réponse exploitable. Le prompt système observé était de 1 035 caractères par requête OpenCode et de 1 253 à 1 425 caractères pour Claude Code. Les outils sont comptés à partir des événements des clients. Les requêtes Claude Code ont atteint la passerelle, mais les délais ont empêché la validation fonctionnelle.

## Limites et sécurité

Le premier essai Claude Code était limité à 150 secondes. Les suivants utilisent 90 secondes. Après une baisse sous 1,5 Gio, trois essais ont été interrompus par la protection mémoire. Une requête annulée a produit HTTP 499. Le 4B a été déchargé avant une nouvelle série. Le lanceur interrompt désormais la campagne entière en cas de pression mémoire.

Les quotas TPM ont été temporairement portés à 8 192 pour les essais puis restaurés. OpenCode dispose de 6 RPM et 2 048 TPM, Claude Code de 2 RPM et 1 024 TPM. Chaque profil garde une requête simultanée. Les sondes ont vérifié 401 sans clé et avec clé invalide, 403 pour l’autre modèle, 200 pour le flux et 429 sur Messages avec une clé de test limitée à 1 TPM. Le [rapport des outils](agents/tool-calling.md) précise les résultats.

Les 16 tests unitaires passent et les 154 dépendances sont cohérentes. Aucun secret actif détecté dans le diff, les fichiers suivis et les profils de test inspectés. Les résultats des modèles de phase 2 sont intacts.

## Dette technique

Phase 4 conserve trois limites à traiter avant une campagne longue. Le watchdog Prisma est désactivé sur Windows. La rotation utilise le remplacement suivi de la révocation. La restauration complète sur une base vide reste à tester. Les quotas ont été vérifiés à faible seuil et leur comportement sur une fenêtre complète reste à mesurer.

Pour la phase 5, réduire les requêtes auxiliaires, vérifier la gestion du raisonnement par les modèles et obtenir un cycle complet d’outil Anthropic. Prévoir une marge mémoire plus élevée avant de répéter la campagne 4B. Ces résultats sont exploratoires et les conditions varient entre clients.

## Phase 5 bis — 28 décembre 2026

Sur le même Dell Vostro 15 3510, les deux agents ont lu un fichier, créé et modifié une fonction, exécuté quatre tests et corrigé une erreur après un premier échec. Claude Code a également produit les réponses exactes `OK` et `37`. OpenCode a exécuté l’outil mais sa réponse contenait du texte supplémentaire. Les deux critères de format restent en échec pour OpenCode.

Base de travail `3e43230`, mesures réalisées pendant le développement de `3290099` et `fa3be73`. Les versions, les paramètres, les reprises et les commandes figurent dans le [guide de diagnostic](agents/troubleshooting.md). Les 19 lignes initiales restent dans `.gateway/agent-results.jsonl`. Les nouvelles mesures sont ajoutées à `.gateway/bis-results.jsonl`. Les profils et les productions restent locaux.

### Décomposition du cycle d’outil

La sonde demande `get_number`, vérifie le nom et les arguments JSON `{}`, renvoie le résultat de la fonction et exige la réponse finale `37`. Les trois interfaces ont terminé leurs flux avec HTTP 200 après simplification de la consigne. Les deux formats de LiteLLM ont transmis correctement l’identifiant d’appel et le retour.

| Interface et étape | TTFT (s) | Durée (s) | Entrée / sortie | Chargement (ms) | Débit moteur (tok/s) |
|---|---:|---:|---:|---:|---:|
| Ollama, premier essai avec système | 39,873 | 40,157 | 159 / 13 | 31 706,9 | 15,85 |
| Ollama, outil sans système | 1,376 | 1,475 | 147 / 16 | 10,8 | 17,95 |
| Ollama, retour | 0,379 | 0,497 | 178 / 3 | 10,1 | 25,33 |
| Chat Completions, outil | 8,692 | 8,763 | 147 / 16 | — | — |
| Chat Completions, retour | 0,447 | 0,558 | 178 / 3 | — | — |
| Messages, outil | 0,996 | 1,133 | 147 / 16 | — | — |
| Messages, retour | 0,489 | 0,651 | 178 / 3 | — | — |

Le premier essai natif a produit du texte sans appel. Sa durée moteur de 40 140,4 ms inclut le chargement. Les deux étapes suivantes ont pris 1 464,2 et 494,3 ms côté moteur. Le débit utilise `eval_count × 10⁹ / eval_duration` avec une durée en nanosecondes. Les flux du proxy ne fournissent pas cette durée. Le premier appel Chat a rechargé le modèle avec un contexte différent. Les latences ne permettent donc pas d’isoler le surcoût de LiteLLM.

Messages annonçait zéro token d’entrée dans `message_start`. Les compteurs PostgreSQL des quatre appels du proxy donnent successivement 147, 178, 147 et 178 tokens d’entrée. La calibration native à un token de sortie donne 38 tokens d’entrée pour la question seule, 55 avec le système et 159 avec le système et l’outil. Les différences de **17 tokens système et 104 tokens d’outil** incluent le formatage du modèle. Ces mesures concernent uniquement la sonde. Pour les agents, les compteurs ne distinguent pas les blocs. Les instructions système observées comptent 939 à 973 caractères pour OpenCode et 1 175 à 1 347 pour Claude Code.

### Résultats des agents avec le 1.7B

Chaque ligne représente une tentative. Le TTFT est mesuré à la passerelle, du début du traitement au premier fragment de texte ou d’outil. La durée du client inclut le lancement, les appels et les outils, hors attente des compteurs. Les tokens sont cumulés sur les requêtes comptabilisées. La RAM disponible au départ et les pics de RAM utilisée et de VRAM sont en Mio et concernent la machine entière.

| Agent | Scénario | Verdict | Durée (s) | TTFT par requête (s) | HTTP | Entrée / sortie | Outils OK / refus | RAM libre / pic | VRAM |
|---|---|---|---:|---|---|---:|---:|---:|---:|
| OpenCode | Texte 1 | Format | 13,11 | 1,203 | 200 | 405 / 72 | 0 / 0 | 2623 / 21885 | 667 |
| OpenCode | Outil 1 | Texte seul | 6,85 | 1,000 | 200 | 492 / 14 | 0 / 0 | 2553 / 21977 | 667 |
| Claude Code | Texte | OK | 5,43 | 4,156 | 200 | 1524 / 2 | 0 / 0 | 2700 / 21784 | 669 |
| Claude Code | Outil | OK | 7,42 | 2,594 / 0,516 | 2 × 200 | 956 / 24 | 1 / 0 | 2463 / 22101 | 669 |
| Claude Code | Lecture 1 | Refus | 7,20 | 2,594 / 0,516 | 2 × 200 | 982 / 61 | 0 / 1 | 2387 / 22079 | 669 |
| Claude Code | Création | OK | 7,51 | 3,125 / 0,516 | 2 × 200 | 1018 / 54 | 1 / 0 | 2236 / 22262 | 669 |
| Claude Code | Modification 1 | Refus | 8,26 | 3,250 / 0,563 | 2 × 200 | 1014 / 83 | 0 / 1 | 2434 / 22087 | 669 |
| Claude Code | Tests 1 | Refus | 6,72 | 3,203 / 0,532 | 2 × 200 | 976 / 56 | 0 / 1 | 2127 / 22150 | 669 |
| Claude Code | Correction 1 | Quota et refus | 79,48 | — / 3,344 / 2,218 / 0,500 | 429 + 3 × 200 | 1951 / 133 | 0 / 4 | 2453 / 22694 | 669 |
| OpenCode | Texte 2 | Format | 17,79 | 1,344 | 200 | 400 / 158 | 0 / 0 | 2343 / 22719 | 669 |
| OpenCode | Outil 2 | Format | 21,33 | 12,032 / 0,500 | 2 × 200 | 1081 / 87 | 1 / 0 | 3965 / 21971 | 669 |
| OpenCode | Lecture | OK | 23,15 | 1,984 / 0,563 | 2 × 200 | 1074 / 177 | 1 / 0 | 2715 / 22294 | 669 |
| Claude Code | Lecture 2 | OK | 5,69 | 2,547 / 0,547 | 2 × 200 | 997 / 35 | 1 / 0 | 2972 / 21625 | 669 |
| Claude Code | Modification 2 | OK | 6,83 | 3,063 / 0,641 | 2 × 200 | 1024 / 51 | 1 / 0 | 2836 / 21608 | 669 |
| Claude Code | Tests 2 | OK | 5,87 | 2,218 / 0,468 | 2 × 200 | 975 / 33 | 1 / 0 | 2760 / 21649 | 669 |
| OpenCode | Création | OK | 11,71 | 2,797 / 0,547 | 2 × 200 | 1077 / 104 | 1 / 0 | 2865 / 21731 | 669 |
| OpenCode | Modification | OK | 13,42 | 3,156 / 0,562 | 2 × 200 | 1105 / 100 | 1 / 0 | 2806 / 22055 | 669 |
| OpenCode | Tests | OK | 12,37 | 2,531 / 0,563 | 2 × 200 | 1054 / 94 | 1 / 0 | 2635 / 22026 | 669 |
| Claude Code | Correction 2 | OK | 8,37 | 2,828 / 0,703 | 2 × 200 | 1237 / 83 | 3 / 0 | 2874 / 21697 | 669 |
| OpenCode | Correction | OK | 10,42 | 2,687 / 0,641 | 2 × 200 | 1249 / 69 | 3 / 0 | 2828 / 21905 | 669 |
| OpenCode | Texte 3 | Format | 6,39 | 1,203 | 200 | 402 / 25 | 0 / 0 | 2581 / 22055 | 669 |

| Agent | Scénarios réussis au moins une fois | Tentatives réussies | Requêtes / comptabilisées | Tokens entrée / sortie | Outils réussis / refusés |
|---|---:|---:|---:|---:|---:|
| OpenCode | 5/7 (71,4 %) | 5/10 (50 %) | 16 / 16 | 8339 / 900 | 8 / 0 |
| Claude Code | 7/7 (100 %) | 7/11 (63,6 %) | 23 / 22 | 12654 / 615 | 8 / 7 |

Les agents n’ont atteint aucun délai maximal dans cette série. La sonde native initiale à 2 048 tokens a dépassé 45 s. Deux départs ont été annulés avant le lancement du client pour mémoire insuffisante. Ils sont exclus des 21 tentatives. Le plus bas niveau relevé pendant un scénario agent était de 1 591 Mio libres. La baisse à environ 863 Mio entre deux essais a mis fin à la campagne.

Les deux corrections réussies ont enregistré trois appels MCP en deux requêtes HTTP. Le premier test a échoué sur quatre entrées. Après écriture par l’agent, les quatre assertions ont réussi, puis le vérificateur a relu le fichier et confirmé le résultat. Cette boucle guidée par la consigne valide le cas `double(x)`. Les résultats ne permettent pas de généraliser aux projets réels ni de classer les clients sur la seule latence.

### Contrôles de clôture

Les 22 tests unitaires passent, y compris les contrôles du vérificateur et du premier événement du flux. Les 154 dépendances sont cohérentes. Les profils permanents conservent leurs alias et quotas. Aucune clé temporaire active ni fichier DPAPI temporaire restant. Les scans n’ont détecté aucun secret actif dans les fichiers suivis, le diff ou les artefacts inspectés. Les résultats des modèles de phase 2 sont intacts. Le modèle a été déchargé, LiteLLM et PostgreSQL arrêtés et Ollama laissé en écoute locale.
