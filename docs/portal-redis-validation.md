# Phase 11 ter — Qualification de la coordination Redis

[ADR 0013](adr/0013-portal-redis-coordination.md) · [Issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23) · [PR #24](https://github.com/farah-ben-harb/localvibecoding/pull/24)

## Périmètre et méthode

Le [workflow Ubuntu](../.github/workflows/portal-quotas.yml) extrait Redis depuis les paquets Ubuntu signés dans le répertoire temporaire du runner. Il vérifie l’architecture, la mémoire et le disque, installe les dépendances Python par empreinte et prépare Prisma. Le [lanceur](../scripts/portal_recipe/trial.py) exécute `python -m scripts.portal_recipe.trial --quotas --redis` sur GitHub Actions, sous un compte sans privilèges, avec le seuil de 4 Gio. La recette utilise des alias de catalogue et un fournisseur déterministe de 32 jetons par réponse.

Le portail HTTPS 8766 communique avec le canal privé 4102 et le premier worker 4101. L’entrée 4103 répartit les requêtes des agents entre 4101 et 4104. Les deux workers partagent PostgreSQL 55433 et Redis TLS 46379. Le fournisseur 11436 répond uniquement aux requêtes de test. Toutes les écoutes sont limitées à `127.0.0.1`.

La [configuration Redis](../scripts/portal_recipe/coordination.py) désactive le port en clair, impose TLS 1.2 ou 1.3, vérifie le certificat et le nom du serveur, désactive l’utilisateur par défaut et utilise une ACL authentifiée. Le mot de passe éphémère est transmis aux workers par leur environnement privé. Le fichier Redis contient son empreinte. Les commandes dangereuses sont exclues, avec les exceptions limitées aux besoins de coordination et de diagnostic. Le journal AOF utilise `appendfsync always` et rejette les journaux tronqués. La mémoire est plafonnée à 256 Mio avec `noeviction`.

## Écarts observés pendant la préparation

- Un index Ubuntu périmé a produit des réponses 404. Le workflow rafraîchit désormais les index signés dans son propre répertoire. Redis 7.0.15 exige une ACL compatible avec cette version.
- Le [test du limiteur natif](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52795769950) a montré que l’interdiction de `TIME` provoque HTTP 503 sans transmission au fournisseur. L’ACL autorise désormais cette seule commande supplémentaire.
- Le [scénario initial](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52796234816) a appliqué les deux limites et la rotation. Un refus RPM a été observé dès la troisième requête du scénario suivant. Le test de concurrence est désormais exécuté après expiration de la fenêtre pour isoler les mesures. Chaque réponse porte désormais l’identifiant du worker de recette.

- La [trace suivante](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52796904561) a montré que l’attente était calculée depuis le premier appel. Le dernier refus de la nouvelle clé datait de moins de 60 s au moment de la reprise. Le scénario attend désormais 61 s depuis le dernier refus et contrôle la minute UTC pendant les rotations et redémarrages.

- Après l’[arrêt brutal de Redis](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52797668355), les contrôles d’admission ont retourné 503, puis la relecture a signalé 142 erreurs `NOPERM`. Les transactions de l’AOF sont soumises à un contrôle du compte interne par défaut. Le compte demeure désactivé et sans mot de passe utilisable. Sa règle ne couvre que les écritures et les transactions nécessaires à la relecture. Le [cas documenté par Redis](https://github.com/redis/redis/issues/14156) décrit ce mécanisme.
- Le [contrôle suivant](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52798497960) a éliminé les refus `NOPERM`, mais les erreurs génériques `ERR` ont interrompu la qualification. Le contrôle vérifie désormais les erreurs de l’outil de relecture, le nombre d’entrées, le marqueur de l’essai et l’état du journal. Un nouvel identifiant de processus Redis doit être validé avant la reprise. La sonde de contrôle utilise RESP2 sans métadonnées `CLIENT SETINFO`, indisponibles sur Redis 7.0.

## Résultats du 30 décembre 2026

**Qualification réussie sur le commit `a4f01a9`.** [Exécution Ubuntu](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52799430984) · [Rapport Markdown et trace JSON expurgée](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52799430984/artifacts/18260598366)

Ubuntu 24.04 x86-64, Python 3.12.10, PostgreSQL 16.16 avec 286 migrations, LiteLLM 1.115.0, Redis 7.0.15 et redis-py 8.1.0. Avant installation, le runner disposait de 14 828 Mio de mémoire et de 86 063 Mio de disque. La recette a démarré avec 14 542 Mio disponibles et a relevé un minimum de 12 715 Mio. Huit ports ont été contrôlés avant et après redémarrage.

| Contrôle | Observation |
|---|---|
| TLS et authentification | Rejet d’un certificat inconnu, du trafic en clair, d’une connexion sans authentification et d’un mot de passe erroné. AOF actif, dernière écriture réussie et politique `noeviction` vérifiée. |
| Quotas partagés | A a utilisé trois requêtes sur les deux workers et deux alias. La quatrième a reçu 429 pour le plafond de 3 RPM. B a ensuite obtenu deux réponses de 32 jetons chacune. La troisième a reçu 429 pour le plafond de 64 TPM. |
| Rotation | Les deux anciennes clés ont reçu 401. Les nouvelles ont reçu 429 en 2,37 s, avec refus par identité `user` pour les requêtes et les jetons. |
| Nouvelle fenêtre | Après 61,06 s depuis le dernier refus, A a obtenu trois réponses et B deux réponses. Les demandes supplémentaires ont été refusées à 429. |
| Arrêt brutal | Le lanceur a envoyé SIGKILL au seul processus Redis de recette. Les workers 4101 et 4104 ont chacun refusé une demande avec 503. |
| Reprise de Redis | Restauration de 18 entrées sur 18. Le contrôle a rejeté l’ancien identifiant d’activation. Le limiteur natif a renvoyé un 503 transitoire, puis les deux profils ont reçu 429. Le scénario a atteint ce résultat en 1,10 s depuis le début de la fenêtre. |
| Redémarrage de LiteLLM | Les deux processus ont redémarré sur le même Redis. A et B ont encore reçu 429 après 18,32 s depuis le début de la fenêtre. |
| Expiration | Après 61,07 s depuis le dernier refus, les mêmes clés ont reçu 200 sur les deux protocoles. |
| Concurrence | Une requête retenue sur 4104 a reçu 200. La requête simultanée sur 4101 a reçu 429 pour `max_parallel_requests`. |
| Isolation et transmission | Les deux tentatives de B sur le modèle 4B ont reçu 403. Les 11 refus 429, les 3 refus 503 et les 2 refus 403 ont tous produit zéro appel au fournisseur. |
| Clôture | Révocations à 200, clés invalidées à 401, zéro clé résiduelle et zéro port ouvert. Aucun secret détecté dans le rapport, la configuration, les journaux PostgreSQL ou la base du portail. |

Le fournisseur a reçu 13 requêtes de génération et quatre lectures du catalogue. Les pages des deux étudiants et de l’administrateur concordaient avec les agrégats LiteLLM après consolidation. Les 416 jetons correspondent à 13 réponses de 32 jetons. Les refus précédant la génération ne sont pas inclus dans les statistiques de consommation.

| Identité | Alias | Requêtes | Entrée | Sortie | Erreurs |
|---|---|---:|---:|---:|---:|
| A | local-qwen-1.7b | 7 | 56 | 168 | 0 |
| A | local-qwen-4b | 1 | 8 | 24 | 0 |
| B | local-qwen-1.7b | 5 | 40 | 120 | 0 |
| Total | Tous | 13 | 104 | 312 | 0 |

Les compteurs de diagnostic Redis incluent des réponses `NOSCRIPT` et `ERR`. Elles sont distinctes des erreurs de consommation. Le serveur a enregistré 12 réponses `NOSCRIPT` sur 47 appels `EVALSHA`, sans commande rejetée par l’ACL après reprise. Le détail des erreurs génériques reste indéterminé. Les contrôles d’admission, de restauration et de concordance ont réussi.

Les 11 tests de frontière ont réussi sur Ubuntu. La [CI générale](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52799431016) a validé 76 tests Windows, 33 tests portables, 41 tests du portail sur chaque plateforme et les contrôles de sécurité.

## Limites de la preuve

Cette qualification couvre deux workers sur le même hôte et un arrêt brutal du processus Redis entre deux requêtes. Elle ne couvre pas une panne de disque, une partition réseau, un redémarrage complet de l’hôte, une perte d’écriture pendant une requête en cours ou une bascule entre plusieurs nœuds Redis. La vérification des 18 entrées est une mesure de cette exécution. Le nombre d’entrées seul ne prouve pas l’intégrité des valeurs. Le maintien des deux refus constitue le contrôle fonctionnel complémentaire.

Les artefacts sont conservés sept jours. La qualification peut être rejouée sur la branche feature depuis une exécution existante de GitHub Actions. Aucun modèle réel, GPU ou agent réel n’est requis.
