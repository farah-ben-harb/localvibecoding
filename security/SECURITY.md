# Politique de sécurité initiale

## Principes

1. **Aucun secret dans Git.** Les mots de passe, clés API, tokens, certificats privés et fichiers `.env` restent hors suivi Git. `.env.example` ne contient que des noms et des valeurs vides ou non sensibles.
2. **Exposition locale uniquement.** Les services de développement écoutent `127.0.0.1` par défaut. Toute exposition réseau, ouverture de port ou publication nécessite une confirmation explicite.
3. **Moindre privilège.** Les agents et serveurs MCP n'accèdent qu'aux chemins et outils nécessaires à leur tâche.
4. **Périmètre strict.** Les actions de l'agent sont limitées au dossier `localvibecoding-lab`, sauf autorisation explicite.
5. **Confirmation avant action sensible.** Demander confirmation avant suppression, écrasement, élévation de privilèges, installation, téléchargement volumineux, déploiement, accès distant ou push Git.
6. **Traçabilité.** Les actions importantes, configurations, versions de modèles et paramètres de benchmark doivent être documentés.

## Menaces initiales

- fuite de secrets par commit, logs ou prompts ;
- outil MCP trop permissif sur le système de fichiers ;
- service local exposé par erreur sur le réseau ;
- consommation excessive d'espace disque, de RAM ou de VRAM ;
- résultats de benchmark non reproductibles ou présentés sans leurs conditions ;
- dépendance ou image non vérifiée lors d'un futur déploiement.

## Contrôles prévus

- revue de `.gitignore` et scan de secrets avant les commits importants ;
- variables locales séparées de la configuration versionnée ;
- allowlists de chemins et d'outils pour les serveurs MCP ;
- healthchecks, ports explicitement documentés et bind local ;
- versions épinglées et provenance documentée pour les images et dépendances ;
- sauvegarde et rétention définies avant de stocker des traces ou prompts.

## Passerelle Windows

Le premier lancement génère 32 octets aléatoires avec `secrets.token_hex`. Windows DPAPI chiffre la clé dans `.gateway/master.secret` pour le compte courant. Git ignore ce dossier. Le serveur déchiffre la clé en mémoire et renseigne `LITELLM_MASTER_KEY` dans son propre processus. Le vérificateur utilise la même protection. Réserver la clé à l’administration et aux tests.

Le filtre autorise la santé, la liste des modèles, le chat et les messages Anthropic des deux alias. Les outils sont limités aux fonctions locales. Les surcharges de fournisseur sont refusées. La création et la révocation de clés exigent la clé maître. La modification du quota exige aussi un indicateur temporaire de maintenance. Un processus local peut appeler Ollama directement ou accéder aux secrets du même compte Windows. Cette configuration suppose un poste de confiance.

La configuration désactive la télémétrie, la journalisation des messages et les journaux d’erreurs en base. Les compteurs de consommation restent actifs. Les sorties du serveur et les journaux d’accès Uvicorn sont désactivés. Le vérificateur affiche uniquement des statuts et des mesures. Les journaux propres à Ollama dépendent de son réglage local.

## PostgreSQL et identités

DPAPI protège les mots de passe, les clés virtuelles et le sel de LiteLLM. Les permissions NTFS limitent les fichiers sensibles au compte courant, à SYSTEM et aux administrateurs. Les secrets déchiffrés restent accessibles au processus qui les utilise. Les sauvegardes PostgreSQL sont sensibles et protégées par les ACL du dossier. Prévoir un stockage chiffré pour toute copie externe.

PostgreSQL écoute uniquement sur 127.0.0.1 avec SCRAM-SHA-256. Les journaux de requêtes et de paramètres sont désactivés. L’application utilise un compte propriétaire de sa base pour les migrations. Un compromis de ce compte permettrait de modifier les données et le schéma de cette base.

Le watchdog de processus Prisma est désactivé sur Windows en raison du comportement de `os.kill`. Le contrôle de démarrage reste actif. En cas de panne, vérifier la base puis redémarrer LiteLLM. Les quotas sont locaux au processus et la rotation par remplacement implique une courte coexistence des clés.

## Exécution des agents

Le lanceur refuse les comptes élevés, crée un profil vierge et transmet uniquement la clé virtuelle du client. L’environnement hérité est limité aux variables Windows nécessaires. Les configurations Git et les identifiants GitHub habituels sont exclus. Un verrou empêche deux campagnes simultanées. Le Job Windows limite l’arrêt aux processus du client. La surveillance échantillonne les connexions TCP et interrompt une connexion externe ou directe à Ollama détectée.

Les processus partagent le compte Windows. Le Job et les règles de permissions ne constituent pas une isolation système. Les variables de proxy et l’échantillonnage TCP ne remplacent pas un pare-feu. Les journaux de session OpenCode peuvent contenir des conversations de test dans `.gateway/runs/`. Réserver cet espace aux données synthétiques. Le rapport de mesures contient uniquement les compteurs et les statuts.

En phase 5 bis, les mêmes restrictions s’appliquent à `.gateway/bis/`. Les clés de test expirent après 30 minutes. Le lanceur les révoque en fin de série et vérifie le refus avant suppression de leur copie DPAPI. Le serveur MCP local autorise uniquement les opérations du scénario sur le fichier fictif. Il rejette les chemins arbitraires et interprète les expressions arithmétiques sans exécuter le code généré. La surveillance interrompt aussi les connexions directes à PostgreSQL.

## MCP et GitHub

Le serveur de phase 7 utilise stdio, des fiches locales approuvées et des métadonnées GitHub filtrées. Aucun outil d’écriture distante n’est disponible. Seul le processus MCP autorisé peut utiliser HTTPS pour les lectures GitHub. Les profils agents restent isolés et l’inférence locale. La [politique MCP](../docs/mcp-security.md) décrit les limites du contrôle Windows. Le [guide GitHub](../docs/mcp-github-integration.md) détaille la révocation d’un éventuel jeton dédié. Les opérations de livraison Git sont réalisées séparément par la personne autorisée.

## Supervision locale

Limiter les écoutes à la boucle locale. Réserver `GET /metrics` de LiteLLM aux diagnostics administratifs. Prometheus collecte uniquement l’exporteur et sa propre instance, sans clé maître. Les labels de l’exporteur utilisent des listes fermées. Interdire tout prompt, réponse, clé, identifiant de requête ou argument MCP dans les séries.

Grafana exige une authentification. Le superviseur charge le mot de passe et la clé de chiffrement depuis DPAPI dans le seul processus Grafana. Désactiver l’accès anonyme, les inscriptions, les mises à jour automatiques, la télémétrie, les tableaux publics et les instantanés externes. Préserver les ACL du répertoire d’installation et de `.gateway`.

Les interfaces de Prometheus et de l’exporteur restent accessibles aux processus locaux. La boucle locale et les ACL ne protègent pas contre un programme exécuté sous le même compte. Les échantillons TCP ne garantissent pas l’absence de connexions transitoires. Voir les [limites de collecte](../docs/observability-architecture.md) et les [contrôles](../docs/phase8-validation.md).

## Charge et résilience

Utiliser une clé virtuelle éphémère par utilisateur. Réserver la clé maître au provisionnement et à la révocation. Interdire les identifiants dans les arguments, résultats et journaux. Le proxy valide le type des options de streaming et limite les options autorisées à `include_usage`. Les contrôles de quotas volontaires se déroulent séparément des mesures de capacité.

Limiter les pannes au laboratoire et vérifier l’absence de clients tiers. Garder les instantanés PostgreSQL dans le répertoire protégé sur D:. La restauration de test utilise uniquement un cluster neuf. La [liste de contrôle](../docs/hardening-checklist.md) et la [procédure](../docs/resilience-testing.md) précisent les conditions d’arrêt et de reprise.

## Profil de phase 10

Utiliser le profil `.venv312` et le [verrou Windows](../config/requirements-windows.lock) pour la pile. L’audit du profil historique Python 3.10 a signalé des vulnérabilités dans `filelock` et `dnspython`. Le [rapport de recette](../docs/final-validation.md) décrit les corrections et les limites.

Les workflows GitHub Actions utilisent des runners hébergés avec lecture seule du contenu, actions épinglées et identifiants de checkout non persistants. Les tests emploient des fixtures. Aucun secret du laboratoire n’est transmis. Les rapports de CI sont conservés sept jours. Toute publication d’une version nécessite une validation explicite.

## Portail Self-Service AI

Le [modèle de menace](../docs/portal-threat-model.md) et le [rapport de validation](../docs/portal-validation.md) couvrent le périmètre simulé. Réserver la base SQLite à un compte local de confiance. Les identités et secrets du laboratoire restent hors du portail. Toute ouverture réseau, intégration SSO ou connexion au gateway permanent nécessite une autorisation distincte.

Le [protocole isolé](../docs/portal-integration-acceptance.md) limite les essais à la boucle locale. Le [scénario de quotas](../docs/portal-quota-ci.md) exige une option explicite, des secrets éphémères et un fournisseur déterministe. Toute insuffisance de mémoire interrompt la recette. Le cumul après rotation a été vérifié sur Ubuntu. La [qualification Redis](../docs/portal-redis-validation.md) confirme la persistance après redémarrage dans la recette isolée. L’ouverture partagée exige une configuration privée dédiée et les contrôles de la [procédure de récupération](../docs/adr/0013-portal-redis-coordination.md#procédure-de-récupération). Protéger le journal AOF et les sauvegardes comme des données sensibles.

## Profils Desktop locaux

Séparer les clés Chat et Code, les limiter au modèle local et les remettre à l’application par un assistant d’authentification protégé par DPAPI. Garder les ports 4001 et 4002 sur la boucle locale. Le profil Code est désactivé après les essais. Vérifier la révocation de sa clé et la fermeture du port 4002.

Limiter Code à un dossier fictif, à un outil autorisé par scénario et au mode Manuel. Les permissions de fichiers sous Windows ne constituent pas une isolation des commandes shell. Les garder interdites dans ce profil. Le serveur MCP n’a besoin d’aucun accès GitHub pour le résumé. Un texte JSON produit par le modèle ne doit jamais déclencher une action. Voir la [qualification Desktop](../docs/agents/claude-desktop.md) et les [limites d’isolation MCP](../docs/mcp-security.md).

## Benchmark Linux

Réserver une pile distincte et un espace réseau limité à la boucle locale. Le [lanceur](../benchmarks/agents/README.md#linux--préparation-hors-ligne) exige un compte sans privilèges et un tube privé pour le provisionnement des clés. Les clients reçoivent uniquement un jeton de relais valable pour la tentative. Vérifier la révocation des clés de test après chaque interruption. L’échantillonnage réseau ne garantit pas la détection des connexions brèves. Restreindre les accès au niveau du système et conserver les résultats hors des dossiers historiques.

La [phase 11 quater](../docs/portal-e2e-validation.md) impose une admission locale après contrôle de la RAM et une surveillance continue du seuil de 4 Gio. Le [profil d’exploitation](../docs/adr/0014-portal-local-runtime.md) exige Redis TLS et bloque les générations en cas de perte de coordination. Les secrets du worker et les profils temporaires des agents restent privés. Vérifier les binaires et le filtrage sortant avant l’exécution réelle.

La [qualification CPU](../docs/portal-e2e-ubuntu.md) utilise des binaires vérifiés et un seul manifeste Ollama. Le réseau de la recette se limite à la boucle locale. Le lanceur enlève les capacités effectives, reconstruit l’environnement sans identifiants externes et contrôle la présence du serveur privé OpenCode. Les tests de refus couvrent les destinations administratives, les appels directs au moteur et les interfaces externes.

Le [profil HTTPS](../docs/portal-https.md) limite les flux publics à deux noms DNS sur TCP 443. La clé maître reste dans le canal privé. Les contrôles TLS, RBAC, CSRF, quotas et disponibilité Redis restent obligatoires derrière le proxy.

Le [profil OIDC](../docs/portal-oidc.md) impose une association préalable du sujet et un rôle local. Préserver la distinction entre la session du portail et le cookie d’autorisation éphémère. Vérifier la révocation des clés lors du départ d’un étudiant.

Exiger les autorisations institutionnelles avant l’ouverture réseau et la qualification sur site. [Préparation ESIGELEC](../docs/esigelec-readiness.md).

Vérifier la révision, le statut des recettes et les rapports expurgés avant validation. [CI et DevSecOps](../docs/portal-devsecops.md).

Réserver les credentials système aux comptes de service et vérifier les sauvegardes avant toute reprise. [Déploiement Ubuntu](../docs/ubuntu-deployment.md).

Limiter l’accès aux métriques et aux événements agrégés au réseau de gestion. [Supervision du portail](../docs/portal-observability.md).
