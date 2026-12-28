# Phase 8 — Validation de l’observabilité

Essais du 28 décembre 2026 sur Dell Vostro 15 3510, Windows 11, Core i7-1165G7, 24 Gio de RAM et NVIDIA MX350 de 2 Gio. Base Git `db91f58` après fusion de la PR #10. Les essais ont accompagné le développement de `3c2fa15` et `3af2ac3`. Voir l’[issue #11](https://github.com/farah-ben-harb/localvibecoding/issues/11) et le [guide de reproduction](monitoring-installation.md).

## Installation et disponibilité

Avant installation, environ 5,7 Gio de RAM et 126 Gio sur D: étaient disponibles. Les ports 3000, 9090 et 9108 étaient libres. Les empreintes SHA-256 des deux archives officielles correspondaient aux valeurs épinglées dans le [script d’installation](../scripts/Install-Monitoring.ps1). Prometheus 3.17.0 et Grafana OSS 13.4.1 fonctionnent sur D:. Python 3.10.3, LiteLLM 1.115.0, Ollama 0.40.25 et PostgreSQL 17.12 ont servi aux essais.

| Contrôle | Observation |
|---|---|
| Prometheus | `/-/ready` disponible. Cibles `lab` et `prometheus` à 1 après leur première collecte. Rétention effective annoncée de 3 jours ou 1 Gio. |
| Grafana | `/api/health` disponible. Recherche sans authentification et avec les identifiants par défaut refusée en HTTP 401. Authentification avec DPAPI réussie. |
| Provisioning | Source `lab-prometheus` en état OK. Les 19 requêtes de panneaux sont passées par `/api/ds/query` avec succès, dont 6 pour la passerelle, 7 pour l’infrastructure et 6 pour MCP. |
| Services | Sondes LiteLLM, Ollama, PostgreSQL et Grafana à 1 après démarrage. |
| Réseau | Écoutes 3000, 9090, 9108 et plugin Grafana sur 10000 en boucle locale. Aucune destination externe observée lors des contrôles TCP. |
| Redémarrage | Supervision arrêtée puis relancée. Le TTFT de 9,11 s et les six succès MCP précédents restent accessibles par `max_over_time`. Les compteurs de l’exporteur ont redémarré à zéro. |

Le premier démarrage Grafana a échoué faute de répertoire pour SQLite. Le superviseur crée désormais ce dossier avant lancement. Une vérification trop précoce a rencontré deux cibles à l’état `unknown`. Le script attend maintenant leur première collecte.

## LiteLLM et IAM

La sonde administrative a confirmé la compatibilité du callback natif. `GET /metrics` renvoie 401 sans clé et avec une clé virtuelle, puis 200 avec la clé maître utilisée uniquement par la sonde administrative. La variante `/metrics/` directement demandée renvoie 404. L’exporteur refuse un hôte différent ou une chaîne de requête par HTTP 404. Les secrets vérifiés étaient absents des réponses de métriques.

Une requête non streamée a d’abord confirmé 24 tokens d’entrée et 2 de sortie. Deux essais en streaming ont ensuite utilisé `local-qwen-1.7b`, température 0, limite 16 tokens, contexte configuré à 4 096 et raisonnement désactivé. Le modèle a été déchargé entre les essais. Chaque série utilise une clé temporaire limitée à 8 RPM et 8 192 TPM, révoquée avec contrôle HTTP 401.

| Essai | HTTP | Entrée | Sortie | TTFT proxy | Durée proxy | Durée client |
|---|---:|---:|---:|---:|---:|---:|
| Première collecte | 200 | 24 | 2 | 9,110 s | 9,188 s | 9,152 s |
| Après redémarrage | 200 | 24 | 2 | 6,734 s | 6,797 s | 6,771 s |

Les deux chronomètres couvrent des périmètres différents. La passerelle termine son instrumentation après l’envoi du flux. Une unique réponse visible par essai et deux mesures au total ne permettent pas de conclure à un gain de performance.

Dans chaque série, les compteurs d’inférence ont enregistré un succès, deux 401 et un 403 pour l’alias interdit. Les compteurs 429 et 5xx sont restés à zéro. Le callback natif a compté six requêtes, dont cinq échecs, car son périmètre comprend les appels de diagnostic. Les deux essais ont confirmé les valeurs du [tableau de bord](monitoring-metrics.md) par PromQL. Les trois contrôles IAM ont été effectués sans modifier les quotas permanents.

## MCP et matériel

La sonde stdio locale a découvert sept outils. Sur neuf invocations, l’exporteur a compté six succès, deux refus de sécurité et une erreur d’argument. Le taux brut est de 66,7 % sur cette série incluant volontairement trois cas négatifs. Les neuf durées internes totalisent 6,395 ms. Les tests de non-régression ultérieurs ont ajouté leurs propres événements.

Au repos après redémarrage, la collecte a indiqué 1 % de GPU, 56 °C, 0 Mio de VRAM utilisée, 1 965 Mio libres et 2 048 Mio au total. Le premier lancement avait renvoyé `NaN` pour NVIDIA. La transmission des variables Windows liées aux répertoires de programmes a permis à NVML de s’initialiser. Pendant la deuxième inférence, Prometheus a relevé 667 Mio de VRAM utilisée et 60 °C. Le minimum de RAM disponible mesuré par la sonde d’inférence était de 3 240 Mio puis de 3 739 Mio.

Avec tous les plugins livrés par défaut, l’arbre de supervision comptait 20 processus et 1 094,4 Mio de RSS sur un relevé ponctuel. Après désactivation des sources inutilisées, six processus sont restés actifs. Sur 60 échantillons à une seconde d’intervalle, la somme des mémoires résidentes atteignait **408,3 Mio en moyenne et 409,4 Mio au maximum**. Le temps CPU cumulé rapporté à la durée et aux huit processeurs logiques représentait **0,136 %**. La mesure inclut les enfants de Grafana et exclut le modèle, la passerelle et la base. La somme des RSS peut compter plusieurs fois des pages partagées.

## Alertes et contrôles

`promtool check config`, `check rules` et `test rules` ont réussi. Les six règles ont été testées en simulation avec conditions positives, délais et cas normaux. Le premier test VRAM a révélé que la division PromQL enlève le label `state`. La fixture a été corrigée. En conditions réelles, `LabServiceDown` est passée de `pending` à `firing` pendant l’arrêt de LiteLLM puis s’est résolue après démarrage. Les autres alertes ont été exercées uniquement en simulation.

Les 45 tests précédents et les 7 nouveaux tests ont réussi. `uv pip check` a validé 155 paquets. Les contrôles de secrets ont porté sur les fichiers suivis, le diff, les journaux et les artefacts locaux. Les ACL des secrets Grafana et de SQLite limitent l’accès au compte courant, aux administrateurs et au système. Le choix interactif d’un mot de passe personnel reste facultatif et n’a pas été exécuté.

Aucune campagne de charge. La validation couvre les API Grafana et les requêtes des panneaux. Le rendu visuel dans un navigateur et l’expiration effective après trois jours restent à vérifier. Les processus de supervision, LiteLLM et PostgreSQL ont été arrêtés après les essais. Ollama reste disponible sans modèle chargé.
