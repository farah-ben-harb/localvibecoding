# Traçabilité des exigences et recette

Les identifiants regroupent les exigences formulées au fil des phases. La lecture se fait de gauche à droite, de l’exigence au critère mesurable puis à la preuve. Les statuts distinguent les vérifications réelles, simulées et partielles. Les tests de CI ne sollicitent aucun modèle ni service du poste.

## Exigences fonctionnelles

| ID | Description | Composant | Critère d’acceptation | Scénario de test | Preuve | Statut et limite |
|---|---|---|---|---|---|---|
| F01 | Servir les modèles locaux | Ollama, LiteLLM | Deux alias et réponse locale | Lire les alias puis tester le 1.7B en streaming | [Recette](final-validation.md) | Réel. Le 4B reste secondaire. |
| F02 | Routage OpenAI et Anthropic | LiteLLM, agents | HTTP 200 sur les deux routes | Invoquer le résumé avec chaque agent | [Recette](final-validation.md) | Réel, 1.7B et clés temporaires. |
| F03 | Persister identités et usages | PostgreSQL, Prisma | Migrations finies, compteurs et clés retrouvés après reprise | Redémarrer puis contrôler la base | [Résilience](phase9-validation.md) | Réel. 286 migrations. |
| F04 | Gérer les identités | IAM, DPAPI | Génération, restriction, rotation et révocation vérifiables | Remplacer une clé et vérifier le refus de l’ancienne | [Phase 4](phase4-validation.md) | Réel. Rotation par remplacement. |
| F05 | Appliquer les quotas par clé | LiteLLM | Refus 429 et isolation de deux utilisateurs | Épuiser A, appeler B, retester après 60 s | [Recette](final-validation.md) | Réel. Seuil TPM très bas pour le test. |
| F06 | Outiller les agents | OpenCode, Claude Code | Appel observé et résultat intégré | Exécuter `get_project_summary` | [Recette](final-validation.md) | Réel. Un outil par session. |
| F07 | Lire et modifier des fichiers fictifs | Banc agents | Fichier vérifiable et test exécuté | Génération, modification et correction après échec | [Phase 5 bis](phase5-validation.md) | Réel et partiel selon la tâche. |
| F08 | Exposer les fonctions MCP | Serveur stdio | Sept schémas découverts, lectures autorisées et refus | Initialiser le client et tester les entrées invalides | [Phase 7](phase7-validation.md) | Réel et simulé. |
| F09 | Consulter GitHub en lecture seule | MCP, API REST | Cinq routes autorisées et refus d’un autre dépôt | Exécuter la sonde publique | [Recette](final-validation.md) | Réel en accès public. Accès privé simulé. |
| F10 | Collecter les mesures | Exporteur, Prometheus | Heure, statuts, tokens, TTFT, MCP et ressources disponibles | Interroger les séries pendant les essais | [Métriques](monitoring-metrics.md) et [recette](final-validation.md) | Réel. GPU dépend du pilote. |
| F11 | Afficher les tableaux | Grafana | Trois tableaux, 19 panneaux et requêtes accessibles | Contrôler l’API et le rendu navigateur | [Recette](final-validation.md) | Réel. Vérification ponctuelle. |
| F12 | Signaler les incidents | Prometheus | Six règles testées et résolution observée | Simuler les seuils et arrêter PostgreSQL | [Phase 9](phase9-validation.md) | Simulation des six règles et panne réelle d’un service. |
| F13 | Automatiser la pile | PowerShell | Démarrage léger, complet, contrôle et arrêt | Démarrer sans charge, arrêter et relancer | [Recette](final-validation.md) | Réel avec Ollama préexistant. |
| F14 | Restaurer une sauvegarde | PostgreSQL | Base vierge et comptages concordants | Restaurer l’instantané sur le port de test | [Phase 9](phase9-validation.md) | Réel. Rôles et permissions hors exercice. |
| F15 | Préparer la version | CI, notes de version | Archive de revue et notes avant validation | Vérifier le contenu et l’empreinte du candidat | [Notes](release-notes-v1.0.0.md) | Préparation. Publication en attente. |

## Exigences non fonctionnelles

| ID | Description | Composant | Critère d’acceptation | Scénario de test | Preuve | Statut et limite |
|---|---|---|---|---|---|---|
| NF01 | Limiter les interfaces | Pile Windows | Écoutes locales uniquement | Inventorier les ports et les processus | [Recette](final-validation.md) | Réel. Contrôle ponctuel. |
| NF02 | Protéger les secrets | DPAPI, Git, CI | Aucune valeur active dans le diff ou les métriques | Scanner la branche et contrôler l’exporteur | [Sécurité](../security/SECURITY.md) | Réel. Détection par motifs et comparaison. |
| NF03 | Limiter les permissions | IAM, MCP | Refus des routes administratives, chemins et dépôts interdits | Tester une clé virtuelle et des entrées hors périmètre | [Phase 9](phase9-validation.md) | Réel. Isolation Windows limitée au compte. |
| NF04 | Écarter l’inférence distante | Clients, passerelle | Connexions d’inférence locales et absence de fournisseur de secours | Observer les ports des agents et vérifier la configuration | [Recette](final-validation.md) | Réel et statique. Connexions brèves potentiellement invisibles. |
| NF05 | Préserver la mémoire | Lanceurs | Seuil de 3 Gio au démarrage et arrêt préventif sous 2 Gio en charge | Exécuter les paliers et contrôler le seuil à quatre | [Méthode](load-testing-methodology.md) | Réel et simulé. Quatre utilisateurs suspendus. |
| NF06 | Reproduire les benchmarks | Banc des modèles | Même scénario et trois répétitions par modèle | Comparer les débits Ollama et les validations | [Rapport](../benchmarks/models/results/benchmark_report.md) | Réel. Échantillon limité. |
| NF07 | Comparer les agents | Banc agents | Même modèle et critères indépendants | Huit tâches, trois répétitions par agent | [Phase 6](phase6-validation.md) | Réel. Comportements différents. |
| NF08 | Mesurer la concurrence | Client asynchrone | Export CSV, JSON, TTFT, P95 et débits individuels | Comparer un et deux utilisateurs à chaud | [Phase 9](phase9-validation.md) | Réel. Aucune extrapolation à 30. |
| NF09 | Reprendre après une panne | Scripts de résilience | Reprise des services et des clés | Pannes contrôlées et redémarrage | [Procédure](resilience-testing.md) et [résultats](phase9-validation.md) | Réel. Ollama isolé. |
| NF10 | Contrôler la qualité | GitHub Actions | Tests Windows et portables, rapports et contrôles de syntaxe | Lancer Lab CI sur la branche et la PR | [Workflow](../.github/workflows/ci.yml) | Hébergé. Services simulés. |
| NF11 | Verrouiller et auditer les dépendances | uv, pip-audit | Empreintes vérifiées, paquets compatibles, aucun avis actif connu | Installer le profil 3.12 et auditer les verrous | [Recette](final-validation.md) | Réel. Le profil 3.10 est historique. |
| NF12 | Limiter l’exposition des données | Supervision | Labels bornés, accès anonyme désactivé et rétention courte | Contrôler les métadonnées et le paramétrage | [Phase 8](phase8-validation.md) | Réel. Expiration après trois jours non observée. |
| NF13 | Préparer la qualification GPU | Guide Ubuntu | [Protocole à 1, 5, 10, 15, 20, 25 et 30 utilisateurs](esigelec-load.md) | Revue des étapes et critères | [Guide](gpu-deployment-guide.md) | Documenté. Exécution distante en attente. |

## Exigences proposées à confirmer

Les objectifs de la [qualification GPU](gpu-deployment-guide.md#recette-à-30-utilisateurs) restent soumis à l’accord des encadrants. Ils ne constituent pas des résultats acquis.

| ID | Description | Composant | Critère proposé | Scénario | Preuve attendue | Statut |
|---|---|---|---|---|---|---|
| P01 | Qualité et disponibilité à 30 utilisateurs | vLLM, LiteLLM | 95 % de flux complets et 95 % de réponses conformes | Paliers progressifs sur la machine autorisée | CSV, JSON, verdicts | À confirmer |
| P02 | Réactivité sous charge | Client, moteur | TTFT médian ≤ 5 s et P95 ≤ 30 s | Comparer avec et sans cache | Mesures du client et du moteur | À confirmer |
| P03 | Budget GPU | vLLM | Cache KV sous 90 % en régime soutenu | Relever les deux GPU pour chaque palier | Séries par carte | À confirmer |

## Phase 11 — Portail Self-Service AI

| ID | Exigence | Preuve | Statut |
|---|---|---|---|
| SS01 | Environnement Windows autonome et cible Ubuntu | [ADR 0009](adr/0009-self-service-portal.md), [guide](portal-guide.md) | Démonstration Windows, cible documentée |
| SS02 | Sessions, RBAC, CSRF, isolation et limites | [Tests](../portal/tests/test_portal.py) | Simulé, OIDC à autoriser |
| SS03 | Modèles autorisés et mesures | [Catalogue](../portal/catalog.py), [résultats](../benchmarks/models/results/benchmark_report.md) | Disponibilité simulée, mesures historiques réelles |
| SS04 | Secret unique, propriété, rotation, doublons et reprise | [Clés](../portal/keys.py), [tests](../portal/tests/test_portal.py) | Simulé |
| SS05 | Limites cumulées après rotation | [Compteurs](../portal/gateway.py), test_quota_across_renewals | Simulation et [qualification Ubuntu](portal-quota-ci.md) après rotation |
| SS06 | Deux agents, trois systèmes, même clé | [Assistant](../portal/wizard.py), test_both_agents_same_key | Configurations testées, clients réels en attente |
| SS07 | Activité, gestion des comptes, supervision et audit | [Tableaux de bord](../portal/dashboard.py), test_dashboard_and_admin | Simulé, métriques réelles indisponibles |
| SS08 | Sécurité, CI, validation et recette | [Rapport](portal-validation.md), [protocole](portal-acceptance.md) | Contrôles locaux, recette réelle soumise à accord |

## Phase 11 bis — Client HTTP privé

| ID | Critère | Preuve | Statut |
|---|---|---|---|
| SS09 | Origine fixe, TLS, liste de routes, erreurs expurgées | [Contrats HTTP](../portal/tests/test_litellm.py) | TLS et refus vérifiés en [recette isolée](portal-admin-recipe-report.md) |
| SS10 | Identité stable, droits, clé unique, rotation, reprise | [Tests d’intégration](../portal/tests/test_integration.py) | Cycle de vie réel, rotation concurrente et réponse perdue |
| SS11 | Agrégats individuels, pagination et données absentes | [Projection](../portal/activity.py) | Réponses fictives et lecture réelle sans consommation |
| SS12 | Cumul après rotation et séparation réseau | [Protocole](portal-integration-acceptance.md) | Séparation locale et cumul après rotation vérifiés. [Réinitialisation sans Redis](portal-quota-ci.md) reproduite. |

## Phase 11 ter — Coordination Redis

| ID | Critère | Preuve | Statut |
|---|---|---|---|
| SS13 | Quotas par identité et clé sur deux workers, rotation, concurrence | [Qualification Ubuntu](portal-redis-validation.md) | Refus 429 et isolation vérifiés |
| SS14 | Authentification, TLS, AOF et absence d’éviction | [Configuration](../scripts/portal_recipe/coordination.py) | Contrôles de sécurité et reprise du journal vérifiés |
| SS15 | Panne Redis, redémarrage des workers, expiration et statistiques | [Scénario](../scripts/portal_recipe/quotas.py) | Refus 503, maintien des 429, retour à 200 et agrégats concordants |
