# Recette finale Windows

**Verdict** — La pile locale a passé la recette fonctionnelle. La version 1.0.0 reste en attente de validation. Le [protocole Ubuntu](gpu-deployment-guide.md) reste à exécuter sur un serveur autorisé.

Essais du 28 décembre 2026 sur Windows 11 x64, Core i7-1165G7, 24 Gio de RAM et NVIDIA MX350 2 Gio. Base Git `7a5ac6f` après fusion de la PR #14. Les essais ont été réalisés pendant le développement de la [phase 10](https://github.com/farah-ben-harb/localvibecoding/issues/15). Le profil de recette utilise Python 3.12.10, LiteLLM 1.115.0, Prisma 0.15.0, PostgreSQL 17.12, Ollama 0.40.25, MCP 2.3.0, OpenCode 2.6.3, Claude Code 2.1.358, Prometheus 3.17.0 et Grafana OSS 13.4.1.

## Recette réelle

Les [commandes de reproduction](user-guide.md) sont indépendantes des bancs historiques. Un démarrage léger, un arrêt puis un démarrage complet ont été réalisés. La pile a été redémarrée une nouvelle fois pour vérifier la persistance et les contrôles de disponibilité.

| Contrôle | Preuve observée | Mode |
|---|---|---|
| Démarrage léger | Santé et liste des alias à 200. PostgreSQL en SCRAM, 286 migrations. Ollama sans modèle chargé. | Automatique et contrôle manuel |
| Démarrage complet | Deux cibles Prometheus actives, quatre services à 1, six règles saines. Six ports de service en boucle locale. | Automatique |
| Inférence | Qwen3 1.7B, clé virtuelle, HTTP 200, flux complet, 24 tokens d’entrée et 2 de sortie. Durée client 17,508 s et TTFT proxy 17,422 s au premier chargement. | Automatique |
| OpenCode | Deux HTTP 200 via Chat Completions, un appel MCP réussi, révision attendue restituée. Durée 20,867 s, RAM libre minimale 2 806 Mio. | Réel |
| Claude Code | Deux HTTP 200 via Messages, un appel MCP réussi, révision attendue restituée. Durée 9,803 s, RAM libre minimale 2 921 Mio. | Réel |
| MCP | Sept outils découverts. Six lectures locales réussies, deux refus de sécurité et un rejet d’argument attendus. | Automatique |
| GitHub | Cinq lectures publiques à 200. Métadonnées du dépôt, liste et détail des issues et PR. | Réel, sans jeton |
| Prometheus | Après la sonde d’inférence et les deux agents, cinq réponses à 200, deux à 401 et une à 403. Compteurs de 2 323 tokens d’entrée et 181 de sortie. | PromQL |
| Grafana | Source saine, accès anonyme refusé. Les 19 requêtes de panneaux sont passées. Les 19 titres ont été trouvés dans Chrome piloté par Playwright, avec graphiques rendus et aucune alerte d’interface. | API et navigateur local |
| Redémarrage | Les deux profils permanents ont répondu 200. Les séries antérieures sont restées accessibles. Démarrage concurrent refusé. | Automatique et contrôle manuel |

Les agents ont utilisé le même alias 1.7B avec des clés temporaires, chacun sur un seul scénario. Cette recette ne remplace pas le [benchmark de 48 tâches](phase6-validation.md). Les temps dépendent du chargement, de la longueur des instructions et des sorties.

## IAM et sécurité

Le contrôle sans clé et avec clé invalide a donné 401. L’accès à l’alias interdit a donné 403. Les trois routes d’administration des clés ont renvoyé 401 avec une clé virtuelle. Les métriques natives ont exigé une identité d’administration. Les métriques publiques de l’exporteur local ne contenaient aucune des valeurs sensibles contrôlées.

Avec deux clés à 1 RPM, la seconde a obtenu 200 après le refus de la première. La première a encore reçu 429 à 30 s, puis 200 à 62,02 s. La clé à 1 TPM a reçu 429 avant et après la fenêtre. Les six clés temporaires ont été révoquées. La base ne contenait ensuite que les deux clés permanentes. Aucune copie temporaire de phase 10 n’est restée dans le coffre.

L’arrêt de la pile a préservé l’instance Ollama déjà active, sans modèle chargé. Un second arrêt a confirmé l’absence de pile gérée. Le démarrage autonome d’Ollama lorsque le port est libre reste à qualifier. Les [essais de panne et de restauration](phase9-validation.md) ont été réutilisés comme preuves.

## CI hébergée et contrôles locaux

Le [workflow Lab CI](../.github/workflows/ci.yml) teste les composants portables sur Ubuntu et l’ensemble des tests sous Windows. Les services, les modèles et les accès privés sont simulés. Les contrôles incluent le chargement des formats, la syntaxe des scripts, les règles Prometheus et les audits. Les actions sont liées à des SHA vérifiés à partir des tags officiels. Les rapports JUnit et les audits sont conservés sept jours.

Le [premier passage GitHub Actions](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52382102583) a réussi sur les trois tâches. Les rapports indiquent 32 tests portables et 64 tests Windows, dont les 32 portables. Les quatre fichiers de dépendances ont été audités sans avis actif. Les contrôles de la branche finale sont consultables dans [GitHub Actions](https://github.com/farah-ben-harb/localvibecoding/actions/workflows/ci.yml).

Les contrôles locaux du profil 3.12 ont confirmé les 64 tests, 151 paquets compatibles, 21 fichiers JSON/YAML, 15 scripts PowerShell, les six règles Prometheus et la syntaxe du workflow. Ruff et Gitleaks ont réussi. L’analyse des fichiers suivis, du diff et des artefacts n’a détecté aucun secret actif. Le contrôle par motifs reste partiel.

## Vulnérabilités et limites

L’audit initial du profil Python 3.10 a signalé 46 avis dans deux dépendances. Les versions corrigées nécessitent Python 3.11 ou plus. La pile utilise maintenant `.venv312`, avec génération Prisma séparée des migrations. L’environnement préexistant a été conservé hors du chemin des lanceurs.

| Paquet | Version initiale | Avis | Version retenue |
|---|---:|---:|---:|
| `dnspython` | 2.8.0 | 2 | 2.9.2 |
| `filelock` | 4.1.0 | 44 | 4.3.0 |

Le nouvel audit n’a signalé aucune vulnérabilité connue dans les 151 paquets. Un audit est une observation datée. Les avis futurs nécessitent une nouvelle vérification. [Métadonnées dnspython](https://pypi.org/project/dnspython/2.9.2/) · [Métadonnées filelock](https://pypi.org/project/filelock/4.3.0/)

Bandit a signalé B104 sur la chaîne `0.0.0.0` du vérificateur de benchmark. La chaîne sert à rejeter cette adresse dans une réponse. Une exception locale B104 documente ce faux positif. Les deux B105 concernent le nom logique du coffre et une expression régulière de jeton GitHub, sans valeur d’accès. Les avertissements de faible gravité liés aux sous-processus et à la résolution de binaires par le chemin système restent à surveiller. Le contrôle bloquant porte sur les niveaux moyen et élevé. Aucun constat de ces niveaux n’est resté ouvert.

La [matrice](requirements-traceability.md) distingue les preuves réelles, simulées et partielles. Les traces réseau sont échantillonnées. Les processus du même compte peuvent accéder aux services locaux. Le palier à quatre, les tests GPU à 30 utilisateurs et l’accès GitHub privé restent à qualifier. La [préparation de la version](release-notes-v1.0.0.md) ne vaut pas autorisation de publication.
