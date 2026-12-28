# Phase 7 — Validation MCP et GitHub

Campagne du 28 décembre 2026 sur Windows 11, Dell Vostro 15 3510, i7-1165G7, 24 Gio de RAM et NVIDIA MX350 de 2 Gio. Python 3.10.3, SDK MCP 2.3.0, OpenCode 2.6.3, Claude Code 2.1.358, LiteLLM 1.115.0, Ollama 0.40.25 et PostgreSQL 17.12. Base Git `8015da7`. Les essais ont accompagné le développement de `3265322` et `d2e83d7).

**Les deux agents ont récupéré les révisions des fiches et le nombre de fichiers modifiés dans la PR #8.** Les cinq routes REST ont été testées avec le dépôt public, sans jeton. L’accès privé a été simulé avec une valeur fictive. La [procédure](mcp-installation.md) permet de reproduire les contrôles.

## Contrôles fonctionnels

Les tests automatisés ont précédé le premier appel externe. Ils ont vérifié l’initialisation stdio et la découverte des sept outils, les schémas, les lectures et la limitation à un seul outil. Les fixtures simulent les réponses REST et les injections dans les champs libres. Les erreurs 401, 403, 404, 429, les redirections, les délais et le dépassement de taille ont été simulés. Les tests de chemins couvrent les traversées, les noms alternatifs, les liens physiques, les points de réanalyse simulés et les documents modifiés.

Trois séries `mcp_check.py --github` ont été effectuées. La première a bloqué une requête valable avant l’envoi HTTP, car deux validations rejetées consommaient le quota REST. Le limiteur a été corrigé et un test de régression ajouté. Les deux séries suivantes ont validé les cinq routes. La dernière a aussi confirmé le refus d’un fichier hors périmètre, d’un dépôt non autorisé et d’un numéro invalide, sans requête HTTP pour ces trois cas.

| Outil | Appels réussis de la dernière série | Durée serveur (ms) | HTTP GitHub |
|---|---:|---:|---|
| Résumé | 3 | Médiane 1,688 | Aucun |
| Documentation | 3 | Médiane 1,406 | Aucun |
| Informations du dépôt | 1 | 946,628 | 200 |
| Liste des issues | 1 | 864,609 | 200 |
| Détail de l’issue #9 | 1 | 1 180,837 | 200 |
| Liste des PR | 1 | 465,124 | 200 |
| Détail de la PR #8 | 1 | 159,367 | 200 |

Le temps du serveur inclut les validations et l’accès distant éventuel. Le temps vu par le client inclut aussi le transport et la conversion des messages. Le premier résumé a pris 275,728 ms côté client et 13,177 ms côté serveur. Les trois mesures de chaque outil local incluent le premier appel. Les durées GitHub sont des observations uniques de la dernière série.

## Agents locaux

Les essais ont utilisé `local-qwen-1.7b` via LiteLLM, avec un contexte de 4 096 tokens. Un seul outil était présenté à chaque agent, avec deux tours et 90 s au maximum. Le client OpenCode en mode `run` a annoncé la connexion MCP mais a envoyé trois requêtes sans outil. Le passage à ACP attend le signal de découverte avant la consigne. Claude Code a reçu le schéma du résumé sur deux essais sans l’invoquer. La formulation explicite de la tâche a permis l’appel.

Les 15 sessions comprennent quatre témoins sans outil et onze essais avec un outil configuré. Six essais sur onze ont abouti à une invocation et à une réponse vérifiée. Les cinq autres ont produit du texte sans appel. Chaque invocation réussie a généré deux requêtes d’inférence. Les contrôles ont vérifié la présence d’une révision ou du nombre de fichiers modifiés, sans conserver la réponse dans le rapport.

| Agent | Outil | Temps outil (ms) | Durée client (s) | Tokens entrée / sortie | RAM libre initiale / minimum (Mio) |
|---|---|---:|---:|---:|---:|
| OpenCode | Résumé | 1,588 | 12,403 | 1 166 / 88 | 3 917 / 3 523 |
| Claude Code | Résumé | 1,642 | 6,859 | 1 107 / 37 | 4 017 / 3 809 |
| OpenCode | Documentation | 1,783 | 12,571 | 1 274 / 70 | 4 567 / 4 128 |
| Claude Code | Documentation | 1,619 | 7,530 | 1 207 / 49 | 4 549 / 4 320 |
| OpenCode | PR #8 | 683,189 | 21,989 | 1 344 / 187 | 4 292 / 3 594 |
| Claude Code | PR #8 | 359,260 | 9,063 | 1 269 / 59 | 4 291 / 4 015 |

Le nombre de fichiers modifiés a été contrôlé indépendamment sur GitHub. Pour OpenCode, la vérification a été effectuée dans la session locale après l’essai. L’option `--expected-files` automatise maintenant ce contrôle. La référence reste dans le vérificateur.

Les six appels MCP des agents ont réussi, sans erreur ni refus. Pour les deux lectures de PR, le surveillant a observé le serveur Python se connecter à GitHub sur 443. Les connexions d’inférence observées étaient locales. Le pic de RAM utilisée sur l’ensemble de la machine était de 20 788 Mio et le pic de VRAM de 669 Mio. Le minimum disponible de 3 523 Mio est resté au-dessus du seuil critique. L’écart de RAM avec le témoin de lecture documentaire est de +5 Mio pour OpenCode et +72 Mio pour Claude Code sur les pics du PC. Ces valeurs incluent les autres processus et ne permettent pas d’isoler la mémoire propre au serveur.

## Coût en tokens

Le script `mcp_tokens.py` a envoyé quatre requêtes Chat Completions avec la même consigne, température 0, un token de sortie et aucun appel exécuté. La référence sans outil a consommé 23 tokens d’entrée. L’ajout d’un schéma a porté la consommation à 137 pour le résumé (+114), 160 pour la documentation (+137) et 202 pour le détail de PR (+179). Ces écarts incluent le formatage du moteur.

Pour la lecture documentaire, le témoin OpenCode comptait 399 tokens d’entrée et 11 de sortie. L’essai complet a consommé 875 tokens d’entrée et 59 de sortie supplémentaires. Le témoin Claude Code comptait 1 542 tokens d’entrée et 14 de sortie. L’essai complet a consommé 335 tokens d’entrée de moins et 35 de sortie de plus. Le client a modifié ses instructions et son contexte entre les conditions. La calibration contrôlée est plus appropriée pour évaluer le coût du schéma seul.

## Bilan et limites

Sur les trois séries de contrôle et les six appels des agents, 48 appels MCP ont produit 38 réussites, six refus de sécurité attendus, trois rejets d’arguments invalides et un refus de quota inattendu. Le taux brut de succès est de 79,2 %. Les neuf refus attendus représentaient 18,8 % des appels. Le défaut de quota corrigé représente 1 appel sur 48, soit 2,1 %. Les 16 requêtes HTTP réellement envoyées à GitHub ont reçu 200. Les appels unitaires simulés sont exclus de ce bilan.

Les 21 requêtes d’inférence des sessions et les quatre de calibration ont été comptabilisées. Les 16 clés temporaires ont été révoquées et les quotas permanents vérifiés. Les 45 tests passent, dont 14 tests MCP. Les 154 dépendances sont cohérentes. Le contrôle de secrets n’a détecté aucune valeur active dans les fichiers suivis, le diff et les artefacts inspectés. Le modèle a été déchargé, LiteLLM et PostgreSQL arrêtés et Ollama laissé sur la boucle locale.

Les essais ne couvrent pas les sept outils dans chaque client. Les appels GitHub des agents portent sur les métadonnées de la PR #8. La procédure DPAPI avec une véritable clé GitHub reste à qualifier si un accès privé est nécessaire. La [politique de sécurité](mcp-security.md) précise les limites de l’isolation Windows.
