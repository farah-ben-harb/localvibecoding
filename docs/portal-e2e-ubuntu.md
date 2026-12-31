# Phase 11 quater — Recette CPU sur GitHub Actions

[Issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23) · [PR #24](https://github.com/farah-ben-harb/localvibecoding/pull/24) · [Diagnostic Windows et preuves précédentes](portal-e2e-validation.md)

Le [workflow Ubuntu](../.github/workflows/portal-e2e.yml) réserve une VM éphémère x86-64. Il s’exécute sur la branche de la PR. Les mesures décrivent exclusivement le runner CPU. Le [workflow de quotas](../.github/workflows/portal-quotas.yml) conserve ses deux workers et son fournisseur déterministe.

## Provenance et isolation

| Composant | Origine et version | Contrôle |
|---|---|---|
| Claude Code CLI | [Paquet officiel Linux](https://registry.npmjs.org/@anthropic-ai/claude-code-linux-x64/2.1.113) 2.1.113 | SHA-512 avant extraction du binaire |
| OpenCode | [Paquet officiel Linux](https://registry.npmjs.org/@opencode/cli-linux-x64/2.6.3) 2.6.3 | SHA-512 avant extraction du binaire |
| Ollama | [Version 0.18.3](https://github.com/ollama/ollama/releases/tag/v0.18.3) | SHA-256 de l’archive Linux x86-64 |
| Qwen3 | [Registre Ollama](https://ollama.com/library/qwen3:1.7b) | Manifeste `8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7` |
| LiteLLM et PostgreSQL | 1.115.0 et PostgreSQL 16 | Verrou Python, 286 migrations |
| Redis | Paquets Ubuntu Noble signés | ACL, TLS, AOF, politique sans éviction |

Le [provisionnement](../scripts/portal_recipe/provision.py) vérifie la provenance et la taille avant tout téléchargement du modèle. La couche de poids mesure 1 359 279 776 octets. Les cinq objets totalisent 1 359 293 444 octets. Le script contrôle leurs empreintes et installe uniquement ce manifeste. Le démarrage Ollama vérifie que le catalogue contient exactement cette référence et qu’aucun modèle n’est déjà chargé.

Deux contrôles précèdent le téléchargement. Le runner doit disposer d’au moins 8 Gio de RAM libre et 9 Gio de disque. Le garde-fou de recette surveille ensuite le plancher de 4 Gio toutes les 250 ms. Le workflow limite la préparation, le parcours et chaque exécution de client. Le [lanceur Linux](../scripts/portal_recipe/linux.py) impose une interface `lo` active, un espace réseau distinct, un compte non privilégié et aucune capacité effective. L’environnement du processus est reconstruit avec une liste restrictive. Les identifiants GitHub et Anthropic sont absents. L’accès aux fournisseurs externes est impossible depuis cet espace réseau.

Le portail HTTPS 8766, le canal administratif 4102 et l’entrée 4103 utilisent le worker LiteLLM 4101. PostgreSQL 55433, Redis TLS 46379 et Ollama 11434 restent sur `127.0.0.1`. Les agents reçoivent uniquement la clé virtuelle de l’étudiant. Les profils sont distincts et les processus sont séquentiels. Le rapport expurgé et la trace structurée sont les seuls artefacts publiés, pour sept jours.

## Procédure et critères de validation

La recette démarre après un push de la branche autorisée touchant le workflow ou les modules E2E. Chaque exécution télécharge ses propres dépendances, puis ferme l’accès réseau extérieur. Le contrôle `--e2e` refuse un environnement Linux sans isolation. Le workflow n’utilise aucun secret de dépôt et l’action de checkout ne conserve pas ses identifiants.

Le premier étudiant reçoit 8 RPM et 32 768 TPM. L’assistant vérifie la même clé pour Claude Code et OpenCode. Claude Code doit retourner `OK`, une fonction Python `double(x)` correcte et le nombre 37 après un appel MCP unique. Le contrôle initial d’OpenCode exigeait exactement `OK`. À partir de la révision `6d161a6`, ce contrôle reste visible comme diagnostic de format. Le scénario fonctionnel distinct vérifie que le résultat de 12 + 19 est 31, sans valeur contradictoire et sans outil. Les erreurs HTTP et les interruptions des agents restent bloquantes. Le portail doit restituer les agrégats de LiteLLM pour toutes les réponses du premier étudiant. La rotation et la révocation sont contrôlées sans nouvelle génération via `GET /v1/models`.

Une seconde identité reçoit 1 RPM et 32 768 TPM. La sonde de débit exécute une requête locale et vérifie le refus 429 avant et après rotation dans la même minute. La qualification des TPM à faible plafond reste documentée dans le [rapport Redis](portal-redis-validation.md). Le nettoyage vérifie les clés résiduelles et les ports. Les rapports contiennent les verdicts et les durées des processus avec démarrage des clients. La latence de génération seule et les performances GPU ne sont pas mesurées.

## Relevés

### Premier essai du 31 décembre 2026

[Exécution 52944400303](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52944400303) · [Rapport et trace](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52944400303/artifacts/18320862598) · Révision `ea2aa1b`.

Le runner a vérifié les deux CLI, Ollama et les cinq objets du modèle. RAM disponible au départ 14 584 Mio, minimum 13 564 Mio. Les sept écoutes privées, les migrations, les contrôles Redis, l’authentification de l’étudiant et l’émission d’une clé ont réussi. L’assistant Claude Code et `GET /v1/models` ont retourné 200.

Les deux premiers processus Claude Code ont quitté avec le code 1 avant réponse du worker. La surveillance du processus enfant a ensuite levé `AccessDenied` pendant le cas MCP. La clôture a révoqué la clé et vérifié zéro port résiduel. Cette tentative n’a produit aucune mesure de génération.

### Deuxième essai

[Exécution 52944987234](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52944987234) · [Rapport et trace](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52944987234/artifacts/18320004627) · Révision `e0da8ca`.

Le contrôle des connexions s’appuie désormais sur l’inventaire du namespace si les descripteurs d’un processus enfant sont inaccessibles. Le minimum de RAM disponible était de 13 226 Mio. Les trois demandes Claude Code ont atteint l’entrée locale. Le relais a refusé la chaîne de requête `beta=true` avec HTTP 403. La vérification OpenCode a relevé un écart de libellé entre le modèle du portail et celui du lanceur avant démarrage du client. L’essai a terminé avec zéro clé et zéro port résiduels.

Le correctif `835b47d` accepte exclusivement `POST /v1/messages?beta=true` en complément de la route existante et retire le paramètre avant transmission. Le contrôle de la destination, du modèle et des droits reste obligatoire. OpenCode reprend le nom du modèle fourni par l’assistant.

### Troisième essai

[Exécution 52945415589](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52945415589) · [Rapport et trace](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52945415589/artifacts/18321367521) · Révision `835b47d`.

Le minimum de RAM disponible était de 11 504 Mio. Claude Code a obtenu quatre réponses HTTP 200 sur `/v1/messages`. La réponse courte était exactement `OK`. Le serveur MCP stdio a confirmé l’unique appel `get_number` et le client a retourné 37. Le contrôle syntaxique a rejeté la sortie de programmation de 45 caractères. L’assistant OpenCode a répondu 200, puis le superviseur a arrêté le client pour une connexion hors de sa liste initiale. La révocation de nettoyage a réussi.

Le correctif `fdcec61` accepte un seul bloc Markdown Python autour de la fonction vérifiée. Le code reste analysé par AST sans exécution. Le superviseur distingue les connexions au serveur privé OpenCode détenu par le client et les destinations interdites. Il refuse les écoutes externes, les accès administratifs et les connexions directes au moteur. Le port 1 du profil de découverte doit rester fermé.

### Quatrième essai

[Exécution 52946102223](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52946102223) · [Rapport et trace](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52946102223/artifacts/18320449999) · Révision `fdcec61`.

Claude Code a réussi les trois scénarios. Le code a satisfait le contrôle AST. Le minimum de RAM disponible était de 11 718 Mio. L’inspection d’OpenCode a observé un port de boucle locale éphémère et interrompu le processus. La clé a été révoquée et les sept écoutes fermées. Le contrôle suivant tient compte de la direction des connexions acceptées par le serveur privé.

### Cinquième essai

[Exécution 52946710504](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52946710504) · [Rapport et trace](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52946710504/artifacts/18322191874) · Révision `af806e9`.

Les deux agents ont atteint Qwen avec la même clé. Les trois scénarios Claude ont réussi. OpenCode a reçu HTTP 200 en 11,73 s, mais son texte de 70 caractères a échoué au contrôle d’égalité avec `OK`. Le portail et LiteLLM ont compté 5 requêtes, 1 156 jetons d’entrée, 66 de sortie et zéro erreur pour alpha. La seconde identité a reçu 200 avec 24 jetons d’entrée et 3 de sortie, puis deux refus 429 de part et d’autre de la rotation en 1,76 s. Les anciennes clés et les clés révoquées ont reçu 401. Minimum de RAM disponible de 11 419 Mio, zéro clé résiduelle et zéro port ouvert.

### Sixième essai

[Exécution 52947323373](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52947323373) · [Rapport et trace](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52947323373/artifacts/18322701251) · Révision `66d95cc`.

La température a été fixée à zéro. Le texte d’OpenCode commençait par `OK` et comportait 73 caractères. L’égalité stricte a échoué. Les trois scénarios Claude ont réussi. Les agrégats ont concordé sur cinq requêtes, 1 154 jetons d’entrée et 76 de sortie. Le minimum de RAM disponible était de 11 703 Mio. Le refus 429 a persisté après rotation. Les deux clés finales ont reçu 401 après révocation.

### Septième essai

[Exécution 52948017784](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52948017784) · [Rapport et trace](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52948017784/artifacts/18322673483) · Révision `df2e163`.

La limite de huit jetons et les séparateurs d’arrêt comprenant l’espace et le saut de ligne ont produit une réponse vide côté OpenCode malgré HTTP 200. Le contrôle l’a rejetée. Les trois scénarios Claude et les contrôles de quotas ont réussi. Les agrégats ont concordé sur cinq requêtes, 1 154 jetons d’entrée et 43 de sortie. Le minimum de RAM disponible était de 11 685 Mio.

### Huitième essai

[Exécution 52948588061](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52948588061) · [Rapport et trace](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52948588061/artifacts/18322963423) · Révision `561d335`.

Les deux tours OpenCode ont produit un texte cumulé de 213 caractères. Le contrôle `OK` a échoué. Les six réponses sous la même identité ont représenté 1 508 jetons d’entrée et 90 de sortie, avec concordance des agrégats. La RAM disponible a atteint un minimum de 11 413 Mio. Les rotations et révocations ont réussi.

### Neuvième essai

[Exécution 52949281313](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52949281313) · [Rapport et trace](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52949281313/artifacts/18324100725) · Révision `6d161a6`.

**Parcours fonctionnel réussi avec une réserve de format.** Le texte OpenCode commençait par `OK.` et comportait 119 caractères. Le diagnostic d’égalité stricte a échoué. Le calcul indépendant a retourné 31 sans outil. Les quatre requêtes Claude Code et les deux requêtes OpenCode ont produit 1 446 jetons d’entrée, 115 de sortie et zéro erreur. Les comptes ont concordé entre LiteLLM et le portail. Pour la seconde identité, 429 avant et après rotation en 1,35 s. Les anciennes clés et les clés révoquées ont reçu 401. Minimum de RAM disponible de 11 586 Mio. Zéro clé et zéro port résiduels.

### Contrôle complémentaire de format

[Exécution 52949889861, tentative 1](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52949889861/attempts/1) · [Rapport](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52949889861/artifacts/18322898317) · Révision `db20784`.

Le contrôle de sécurité Redis a interrompu le premier passage sur une erreur de connexion après la vérification initiale TLS et AOF. Les agents n’ont pas démarré. Le runner a arrêté PostgreSQL, Redis et Ollama et vérifié la fermeture des ports. La relance conserve la même révision et les mêmes contrôles.

[Exécution 52949889861, tentative 2](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52949889861/attempts/2) · [Rapport](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52949889861/artifacts/18323677141).

Le réglage d’arrêt au point sur la seule demande de confirmation OpenCode n’a pas résolu le problème. Les deux demandes OpenCode ont reçu HTTP 200 mais ont échoué aux contrôles de contenu. Les trois scénarios Claude ont réussi. Les agrégats ont concordé sur six requêtes, 1 446 jetons d’entrée et 88 de sortie. Le minimum de RAM disponible était de 11 695 Mio. Les refus après rotation et révocation ont été confirmés. Le profil de la neuvième exécution a été rétabli pour le contrôle de reproductibilité.

### Contrôle de reproductibilité

[Exécution 52950874509](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52950874509) · [Rapport et trace](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52950874509/artifacts/18323724256) · Révision `9f03b6e`.

Les deux modules de recette sont identiques à ceux de `6d161a6`. La réponse courte OpenCode commençait par `OK.` et comportait 119 caractères. La réponse arithmétique de 61 caractères sur cinq lignes a échoué au contrôle. La sortie complète reste privée. Les preuves disponibles ne permettent pas d’attribuer l’écart au modèle, au contexte du client ou au format du résultat.

Les trois scénarios Claude ont réussi. Les deux CLI ont reçu six réponses HTTP 200 sous la même clé. Le portail a compté 1 440 jetons d’entrée, 125 de sortie et zéro erreur. Les agrégats LiteLLM correspondent exactement. La mémoire disponible est passée de 14 322 à un minimum de 11 651 Mio. Le nettoyage a vérifié zéro clé et zéro port résiduels.

## Verdict de phase

**Recette réelle exécutée. Validation fonctionnelle partielle.** L’intégration est établie sur les deux routes locales. La réponse arithmétique OpenCode a été validée sur une exécution et a échoué lors de la répétition du même profil. Le contrôle strict `OK` reste en échec. La [qualification Redis](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52950874363) et la [CI générale](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52950882176) ont réussi. Le contrôle E2E conserve le statut d’échec de la dernière exécution.

| Contrôle | Constat sur le dernier runner |
|---|---|
| Étudiant et clé virtuelle | Authentification, synchronisation, création et vérifications des deux assistants en HTTP 200 |
| Claude Code CLI | `OK`, validation AST de `double(x)`, un appel MCP en lecture seule et résultat 37 |
| OpenCode | Deux HTTP 200, échec des deux contrôles de contenu |
| Consommation cumulée | 4 requêtes Messages et 2 requêtes Chat Completions, 1 440 entrées et 125 sorties en jetons |
| Quotas alpha | 8 RPM et 32 768 TPM confirmés par relecture |
| Quota beta | 1 RPM, première génération 200 avec 24 jetons d’entrée et 3 de sortie, refus 429 avant et après rotation en 2,33 s |
| Rotation et révocation | Anciennes clés 401, nouvelle clé alpha 200, clés finales révoquées 401 |
| Ressources, isolation et nettoyage | 11 651 Mio disponibles au minimum, uniquement `lo`, sept écoutes privées puis zéro, aucune clé résiduelle |

Les 18 tests de frontière, les 99 tests Windows, les 58 tests portables, les 41 tests du portail sur chaque plateforme, les contrôles de configuration et les scans de sécurité ont réussi. Les [essais complémentaires sur la machine 5](portal-e2e-machine5.md) sont préparés pour isoler la cause de la variabilité. La recette locale Windows reste suspendue.

## Reproduction et limites

Le workflow de recette vise la branche `feat/portal-litellm-integration`. Son lancement depuis cette branche impose un runner GitHub hébergé. Pour répéter une exécution existante avec le même commit, utiliser `gh run rerun <identifiant>`. Les rapports précédents conservent leur propre identifiant d’artefact et leur numéro de tentative.

L’isolement repose sur le noyau Linux. Après préparation, les processus n’ont qu’une interface de boucle locale. Le contrôle des sockets est un complément ponctuel. Cette preuve concerne le trafic d’inférence durant la recette. Les téléchargements précédents sont limités aux dépendances et aux objets du modèle. La vérification logicielle du canal et les restrictions d’environnement s’appliquent indépendamment de la disponibilité de Redis.

La recette vérifie les API du portail et les deux CLI, avec un serveur Ollama CPU et un étudiant à la fois. Les contrôles de rendu du navigateur, l’accès partagé et les performances de la machine 5 sont hors périmètre. Le verdict du calcul et le diagnostic d’égalité stricte sont publiés séparément. La phase 12 attend une validation distincte.
