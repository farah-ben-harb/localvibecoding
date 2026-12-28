# Phase 9 — Charge, résilience et durcissement

Essais du 28 décembre 2026 sur Dell Vostro 15 3510, Windows 11, Core i7-1165G7, 24 Gio de RAM, NVIDIA MX350 2 Gio. Python 3.10.3, Ollama 0.40.25, LiteLLM 1.115.0, PostgreSQL 17.12, Prometheus 3.17.0 et Grafana OSS 13.4.1. Base Git `292625a` après la fusion de la PR #12. Développement et essais sur la branche de l’[issue #13](https://github.com/farah-ben-harb/localvibecoding/issues/13).

## Charge locale

[CSV par requête](../benchmarks/load/results/results.csv) · [JSON et agrégats](../benchmarks/load/results/results.json) · [Graphiques](../benchmarks/load/results/comparison.png) · [Méthode](load-testing-methodology.md)

Le premier préchauffage a réussi en 13,56 s, avec un TTFT de 9,72 s. Le minimum de RAM libre a atteint 2 562 Mio et le contrôle avant le premier palier a suspendu la campagne. Les quatre clés ont été révoquées. L’exporteur NVIDIA fournit des octets. La première version du client les affichait comme des Mio. La conversion a été corrigée et testée avant la campagne publiée.

Après libération de mémoire, le modèle a été rechargé pour une nouvelle campagne. Le préchauffage a pris 11,74 s, avec un TTFT de 9,71 s. Ollama a indiqué un contexte de 4 096 et une répartition de 67 % CPU et 33 % GPU. Les deux préchauffages sont exclus de la comparaison. Le CSV contient le second préchauffage et les 15 requêtes à chaud.

| Mesure à chaud | 1 utilisateur | 2 utilisateurs |
|---|---:|---:|
| Succès et réponses conformes | 5/5 | 10/10 |
| Durée du palier | 18,262 s | 33,201 s |
| Requêtes/s | 0,274 | 0,301 |
| Tokens d’entrée / sortie | 235 / 195 | 470 / 390 |
| Débit global de sortie | 10,68 tokens/s | 11,75 tokens/s |
| Débit par utilisateur | 10,68 tokens/s | 5,87 tokens/s chacun |
| TTFT médian / P95 | 0,166 / 0,398 s | 3,277 / 4,496 s |
| Latence médiane / P95 | 3,790 / 4,699 s | 6,596 / 8,502 s |
| Intervalle médian premier–dernier fragment | 3,447 s | 3,033 s |
| CPU moyen / pic | 96,79 / 100 % | 95,11 / 100 % |
| RAM libre minimale / RAM utilisée maximale | 3 167 / 21 142 Mio | 3 587 / 20 723 Mio |
| VRAM maximale | 667 Mio | 667 Mio |
| Délais dépassés / erreurs HTTP | 0 / 0 | 0 / 0 |

À deux utilisateurs, le débit global augmente d’environ 10 % et le débit individuel baisse de 45 %. L’essentiel du délai supplémentaire apparaît avant le premier fragment. Le temps d’attente exact reste inconnu. La charge CPU du poste est élevée à chaque palier. Pour un usage interactif, un seul utilisateur offre la meilleure réactivité parmi les niveaux mesurés.

Le palier à quatre a été suspendu car la RAM disponible au moment de la décision était inférieure à 4 096 Mio. Les mesures ne permettent pas d’estimer la capacité à quatre utilisateurs. Les échantillons de 5 et 10 réponses rendent le P95 descriptif. Le test répète un seul prompt, sans comparer d’autres longueurs de contexte.

Prometheus et Grafana sont restés actifs. Les 17 requêtes, comprenant les deux préchauffages, ont donné 799 tokens d’entrée et 663 de sortie dans Prometheus, soit 47 et 39 par réponse. Aucun refus IAM ou dépassement de quota pendant la campagne de capacité.

## IAM et sécurité

Le [contrôle IAM](hardening-checklist.md) a utilisé trois nouvelles clés. Les clients sans clé et avec clé invalide ont reçu HTTP 401. La tentative d’utiliser le 4B a reçu 403. Les trois routes d’administration des clés ont refusé la clé virtuelle par HTTP 401. Les métriques natives ont renvoyé 401 sans clé, avec clé invalide et avec clé virtuelle. L’exporteur a refusé un hôte différent et une chaîne de requête par 404.

| Test | Résultat observé |
|---|---|
| A, 1 RPM et 8 192 TPM | 200 puis 429. À 30,00 s, 429. À 62,02 s, 200. |
| B, mêmes quotas | 200 malgré le refus de A, puis 429 au deuxième appel de B. |
| Clé à 10 RPM et 1 TPM | 429 au premier appel et après la fenêtre. La requête dépasse le plafond à elle seule. |
| Révocation | HTTP 200 pour la suppression, puis 401 sur la clé révoquée. |
| Profils permanents | OpenCode et Claude Code ont chacun obtenu 200 sur la liste des modèles après les redémarrages. |
| MCP | Six lectures réussies, deux refus de sécurité et une erreur d’argument attendue. Aucune lecture distante. |

Les 14 clés temporaires des deux campagnes, des sondes IAM et des exercices de panne ont été révoquées. Le contrôle final a donné zéro clé de phase 9 en base et zéro copie DPAPI temporaire. Aucune valeur secrète connue n’a été retrouvée dans l’exposition de l’exporteur. Les écoutes contrôlées étaient locales. Le durcissement des options de streaming a été testé avec les requêtes valides et les types ou champs interdits.

## Reprise des services

| Exercice | Résultat |
|---|---|
| PostgreSQL | Arrêt contrôlé. Alerte après 90,50 s d’attente. Démarrage en 0,421 s. Durée totale du cycle 91,39 s. Alerte résolue après 29,14 s d’attente supplémentaire. |
| Prisma | Même processus durant l’arrêt de la base. Vivacité et liste des modèles en cache à 200. Après reprise, 286 migrations vérifiées, clé reconnue dès la première sonde en 0,156 s et révocation réussie. |
| LiteLLM | Arrêt en 2,531 s. Démarrage en 40,187 s. Nouveau processus Prisma et accès rétabli avec la même clé. |
| Prometheus et Grafana | Arrêt en 2,00 s, démarrage en 4,281 s. Contrôle complet en 32,234 s supplémentaires. Les 19 requêtes de panneaux sont passées. |
| Ollama isolé | Chat à 200 avant l’arrêt, 500 en 4,53 s pendant la panne. API rétablie en 10,438 s et chat à 200 en 19,078 s depuis la relance. L’instance habituelle sur 11434 a répondu 200 durant la panne. |

La sonde de supervision a échoué au premier redémarrage, avant que les règles aient toutes été évaluées. La vérification manuelle suivante a réussi. Le script attend désormais l’état sain des six règles et le deuxième redémarrage a confirmé la reprise. La [procédure](resilience-testing.md) précise les frontières de chaque essai.

## Restauration et contrôles finaux

L’instantané PostgreSQL de 509 554 octets a été restauré sur une base vierge du cluster temporaire sur 55432. Le premier contrôle d’espace disque exigeait une chaîne de caractères sous Windows. Après correction, la restauration a pris 1,610 s et l’exercice complet 16,796 s. Les comptages des 131 tables, dont 286 migrations et deux clés, concordaient avec la source avant et après. Le cluster et l’archive temporaires ont été supprimés. Les comptages ne suffisent pas à prouver l’identité de chaque ligne.

Les 64 tests Python ont réussi, dont les 52 précédents. Les 155 paquets de l’environnement sont compatibles. Le contrôle des fichiers suivis, du diff et des artefacts a donné zéro alerte de secret. Les agrégats ont été recalculés à partir des 16 lignes du CSV et comparés au JSON. La configuration de la passerelle, les quotas permanents et les historiques précédents ont été préservés.

Les services démarrés pour les essais ont été arrêtés. Seul Ollama reste actif, sans modèle chargé. Le [protocole machine 5](gpu-qualification-plan.md) est une préparation pour Ubuntu et vLLM. Aucune mesure n’a été effectuée sur ce serveur.
