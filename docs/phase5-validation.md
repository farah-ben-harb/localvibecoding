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
