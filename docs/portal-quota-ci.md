# Phase 11 bis — Qualification des quotas sur GitHub Actions

[Issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23) · [PR #24](https://github.com/farah-ben-harb/localvibecoding/pull/24) · [Protocole](portal-integration-acceptance.md) · [Arrêts Windows](portal-quota-validation.md)

## Environnement mesuré le 30 décembre 2026

Le [workflow Ubuntu](../.github/workflows/portal-quotas.yml) s’exécute sur un runner GitHub hébergé Ubuntu 24.04 x86-64, sous un compte sans privilèges. Le [premier essai](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52785895120) a relevé 14 762 Mio de RAM et 86 063 Mio de disque disponibles avant installation. Le minimum de RAM pendant cet essai était de 13 693 Mio. Le seuil de 4 096 Mio reste surveillé toutes les 250 ms.

Python 3.12.10, LiteLLM 1.115.0, PostgreSQL 16.16 et Prisma 5.17.0. Les 150 dépendances Python sont vérifiées par empreinte à partir du verrou Windows, après retrait du seul paquet `pywin32`. Les 286 migrations ont été appliquées dans un cluster privé. Les binaires PostgreSQL de l’image sont utilisés directement, sous le compte du runner. Le mot de passe initial passe par l’entrée standard. Les services de recette écoutent uniquement sur la boucle locale.

Le [lanceur](../scripts/portal_recipe/trial.py) exécute la qualification avec l’option `--quotas`. Le portail conserve l’administration HTTPS privée. Les deux routes côté agents sont `POST /v1/messages` et `POST /v1/chat/completions`. La réponse déterministe contient 8 jetons d’entrée et 24 de sortie. Aucun client réel, modèle ou GPU n’est nécessaire.

## Diagnostic de compatibilité

Les deux premiers essais ont confirmé les refus 403 sur les deux protocoles pour un modèle interdit, sans appel au fournisseur. La première requête autorisée a atteint le fournisseur et a reçu 403. Le [diagnostic](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52786357186) a identifié un refus de route du fournisseur. LiteLLM peut traduire les messages Anthropic vers l’API Responses du fournisseur OpenAI. Le [fournisseur déterministe](../scripts/portal_recipe/fixture.py) implémente désormais les deux formats de réponse. L’entrée des agents continue à refuser `/v1/responses`.

## Exécution et preuves

Le workflow se déclenche sur les modifications du lanceur, du portail, du verrou ou du workflow sur la branche feature. Une nouvelle exécution peut être demandée depuis GitHub Actions à partir d’une exécution existante. Les contrôles fonctionnels restent distincts des tests hors ligne de la CI générale.

Le résultat Markdown et la trace JSON sont les seuls fichiers publiés par ce workflow, pour sept jours. Le contrôle de secrets précède la publication. Les clés résiduelles sont révoquées après vérification de leur propriétaire. Le lanceur arrête ses processus et supprime le répertoire temporaire, puis le workflow contrôle les six ports et l’absence de données résiduelles. En cas d’interruption brutale, la destruction du runner éphémère élimine le cluster local et les secrets temporaires.

## Premier scénario complet

Le [rapport du commit cde52d7](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52786885635) a confirmé l’adaptation du fournisseur. Les messages Anthropic ont donné lieu à trois appels `/v1/responses` et les requêtes de chat à six appels `/v1/chat/completions`. L’exécution a échoué au contrôle des compteurs après redémarrage. Le fournisseur a reçu neuf requêtes de génération et deux lectures du catalogue. Les trois tableaux de bord concordaient sur les neuf réponses après consolidation.

Sur la même fenêtre, la rotation a pris 1,09 s pour les deux étudiants et les deux nouvelles clés ont reçu 429. Pour B, le redémarrage du proxy a permis une requête supplémentaire à 200 après un refus 429, à 12,44 s du début du scénario de redémarrage. Les deux anciennes clés et les deux clés finales révoquées ont reçu 401. Le seuil mémoire a été respecté avec un minimum de 13 749 Mio.

## Verdict du commit e7843ce

**Défaut bloquant au redémarrage.** Le [runner Ubuntu](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52787656264) a observé une réinitialisation des deux compteurs malgré le maintien du cluster PostgreSQL et des clés. Les limites ont résisté à la rotation. Le contrôle `qualify` reste en échec tant que la persistance est insuffisante.

Le runner a relevé 14 677 Mio de RAM et 86 063 Mio de disque disponibles avant installation. La recette a démarré avec 14 569 Mio disponibles et atteint un minimum de 13 821 Mio. Toutes les étapes de nettoyage ont réussi. [Rapport Markdown et trace JSON](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52787656264/artifacts/18256104870)

| Contrôle | Mesure |
|---|---|
| Modèle interdit | B a demandé le 4B sur les deux protocoles. Deux refus 403, zéro transmission. |
| RPM et cumul | A à 3 RPM et 2 048 TPM. Trois requêtes à 200 avec la même clé, sur les deux protocoles et les deux alias, puis 429 sur la quatrième. |
| TPM et isolation | B à 30 RPM et 64 TPM a pu envoyer deux requêtes sur le 1.7B après saturation de A. La troisième a reçu 429. Les réponses ont totalisé 64 jetons. |
| Rotation | Les anciennes clés ont reçu 401. Les nouvelles ont reçu 429, avec portée `user` pour les deux limites. Durée totale de 1,51 s dans la même minute. |
| Concurrence | La première requête a été retenue au fournisseur. La seconde a reçu 429 pour `max_parallel_requests` avant libération de la première, qui a reçu 200. |
| Redémarrage | Après expiration de la première fenêtre, les deux profils ont consommé leurs quotas. Les refus 429 à 16:08:27 UTC sont devenus des admissions 200 à 16:08:46 UTC. Durée totale de 19,45 s. Le seul processus redémarré était LiteLLM. |
| Transmission | Les sept refus 429 et les deux refus de modèle 403 ont tous produit zéro appel au fournisseur. Les douze réponses 200 ont chacune produit un appel. |
| Clôture | Deux révocations finales à 200, deux vérifications à 401, zéro clé résiduelle et zéro port ouvert. Aucun secret détecté dans le rapport, les journaux contrôlés ou la base du portail. |

Les trois tableaux de bord ont concordé avec les agrégats de LiteLLM après consolidation, y compris les deux admissions après redémarrage. Les refus amont ne figurent pas dans les erreurs de consommation de cette exécution. Le total de 384 jetons correspond aux douze réponses du fournisseur.

| Identité | Alias | Requêtes | Entrée | Sortie | Erreurs |
|---|---|---:|---:|---:|---:|
| A | local-qwen-1.7b | 6 | 48 | 144 | 0 |
| A | local-qwen-4b | 1 | 8 | 24 | 0 |
| B | local-qwen-1.7b | 5 | 40 | 120 | 0 |
| Total | Tous | 12 | 96 | 288 | 0 |

La [CI générale](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52787656246) a passé les contrôles de sécurité et les suites Windows (74 tests), portable (33 tests) et portail (41 tests sur chaque plateforme). Les neuf tests du lanceur ont aussi réussi sur Ubuntu.

## Correction proposée et critères de validation

La configuration de recette utilise un seul processus LiteLLM sans Redis. La réinitialisation constatée est cohérente avec des compteurs de débit en mémoire. Les agrégats PostgreSQL persistent et servent à la consultation. Ils ne constituent pas une réservation de débit atomique.

Pour une prochaine recette isolée, configurer un Redis de coordination privé via `general_settings.coordination_redis` et activer `general_settings.fail_closed_rate_limit_enforcement`. Conserver les limites sur l’identité stable et sur la clé. Utiliser une instance dédiée avec authentification, chiffrement du transport, persistance, expiration des fenêtres et politique sans éviction. La configuration doit rester indépendante du cache des réponses. L’activation de cette option doit être accompagnée d’un contrôle de disponibilité avant admission, y compris au démarrage.

Rejouer les tests des deux protocoles après rotation et redémarrage du proxy, puis vérifier les refus pendant une panne du stockage et le comportement après sa restauration. Exiger zéro appel au fournisseur pendant les refus et un résultat 429 tant que la fenêtre reste épuisée. Contrôler aussi les admissions après expiration normale de la fenêtre. Si la coordination native ne couvre pas ces cas, appliquer une réservation atomique par identité dans le canal d’entrée avant transmission. Tenir compte des requêtes en cours et ajuster les jetons sur confirmation de l’usage.

La [qualification de la phase 11 ter](portal-redis-validation.md) a confirmé la persistance avec Redis sur le runner Ubuntu. Les services permanents, les agents réels et Qwen sont hors périmètre. La qualification de bout en bout attend une nouvelle validation.
