# Machine 5 — Reproductibilité des réponses OpenCode

**Protocole préparé, exécution soumise à autorisation.** La [recette CPU Ubuntu](portal-e2e-ubuntu.md) a vérifié l’accès des deux CLI avec une clé commune. La répétition du calcul OpenCode a échoué après un premier succès. Ce protocole vise uniquement à déterminer l’origine de cette variation. La [campagne GPU](machine5-agent-benchmark.md) relève d’une autre validation.

## Préparation

1. Réserver un créneau, un compte non privilégié et un répertoire privé non partagé. Relever les caractéristiques de la machine, les versions, les empreintes des binaires et la RAM disponible. Suspendre l’essai si des services occupent les ports ou si la réserve passe sous 4 Gio. Le seuil initial du profil CPU est de 7 441 Mio.
2. Préparer hors ligne les dépendances du [runner Ubuntu](../.github/actions/portal-linux/action.yml) et les clients épinglés. Inventorier le modèle déjà disponible. Vérifier le manifeste `8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7`, la taille de 1 359 293 444 octets et les cinq empreintes. En cas d’absence ou d’écart, suspendre la préparation. Tout téléchargement sur cette machine nécessite un accord distinct.
3. Réserver un espace réseau contenant uniquement `lo`, sans route vers Internet. Faire vérifier son identité, les capacités et l’absence de secrets hérités par un opérateur indépendant. Utiliser un cluster PostgreSQL 55433, un Redis TLS 46379, un worker 4101, le canal administratif 4102, l’entrée 4103, le portail HTTPS 8766 et un Ollama dédié 11434. Contrôler chaque écoute sur `127.0.0.1`.
4. Le [lanceur actuel](../scripts/portal_recipe/trial.py) est réservé à GitHub Actions sur Linux. Avant toute exécution sur la machine 5, prévoir un point d’entrée local validé avec les mêmes contrôles et les tests de refus associés. Conserver la vérification d’espace réseau et la séparation des processus. Les variables de l’environnement GitHub ne doivent pas être simulées.

## Contrôle reproductible

Rejouer les cas de la révision `6d161a6` avec le même modèle, le contexte de 4 096 jetons, la température zéro et un seul agent à la fois. Utiliser les profils temporaires d’origine. Conserver les mêmes prompts et les mêmes règles de validation. Fixer la graine si le moteur et l’adaptateur la supportent et consigner sa valeur effective. Relever aussi le nombre de threads et le moteur CPU utilisé.

| Étape | Action et critère |
|---|---|
| A | Créer l’étudiant et sa clé, relire les quotas, confirmer le modèle via `GET /v1/models`. |
| B | Exécuter Claude Code. Attendre `OK`, une fonction vérifiée par AST et un seul appel MCP `get_number` avec résultat 37. |
| C | Exécuter OpenCode avec la même clé. Vérifier séparément la réponse exacte `OK` et le calcul 12 + 19. Comparer les résultats à 31 sans accepter de valeur contradictoire. |
| D | Répéter trois fois le parcours avec un profil neuf et des identités distinctes. Respecter les fenêtres de débit et conserver tous les verdicts, y compris les échecs. |
| E | En cas d’écart, comparer le nombre de messages, la taille du contexte, les paramètres effectifs et le nombre d’événements du flux. Comparer localement le contenu reçu par le client avec celui transmis par le worker. N’exporter que les verdicts et les mesures agrégées. |
| F | Pour chaque identité, comparer les agrégats du tableau de bord au nombre de requêtes acceptées. Vérifier la rotation et la révocation. Avec une seconde identité à 1 RPM, confirmer le refus 429 avant et après rotation dans la même fenêtre. |

Le diagnostic distingue une réponse incorrecte du moteur, une différence d’instructions entre clients et une erreur d’assemblage du flux. Conserver les comparaisons de contenu dans le répertoire privé pendant la session. Le rapport expurgé indique la concordance, la présence du résultat attendu et un éventuel résultat contradictoire. Aucun prompt, contenu généré, identifiant d’usage ou secret ne figure dans les artefacts.

## Arrêt et décision

Arrêter sur perte de coordination, défaut d’isolation, écoute imprévue, secret détecté ou RAM inférieure au plancher. Limiter chaque processus agent à 90 secondes et chaque parcours à 12 minutes. Révoquer les clés temporaires par le canal privé, vérifier leur refus, fermer les services de la seule recette et confirmer la disparition des sept écoutes. Détruire les données temporaires de la campagne.

Une validation de reproductibilité exige trois résultats arithmétiques corrects sur trois, des agrégats concordants et la réussite des contrôles de sécurité. Documenter séparément la conformité stricte de la réponse courte. Chaque mesure indique le matériel et le moteur de l’exécution correspondante. Le passage au GPU, l’ouverture du réseau et la phase 12 nécessitent une validation distincte.
