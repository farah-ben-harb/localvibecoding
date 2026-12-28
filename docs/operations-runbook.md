# Exploitation et reprise

Le [profil Windows](installation-guide.md) utilise un compte standard. Les services sont lancés à la demande. Les commandes de gestion s’exécutent dans PowerShell à la racine du dépôt.

## Séquence de démarrage

```mermaid
sequenceDiagram
    participant S as Start-Stack
    participant O as Ollama
    participant P as PostgreSQL
    participant L as LiteLLM
    participant M as Supervision
    S->>S: Contrôler mémoire, ports et marqueurs
    S->>O: Réutiliser ou lancer le serveur local
    O-->>S: Version disponible
    S->>P: Démarrer le cluster
    P-->>S: SCRAM et migrations vérifiés
    S->>L: Démarrer et vérifier l’écoute
    L-->>S: Santé HTTP 200
    opt Mode complet
        S->>M: Lancer Prometheus, exporteur et Grafana
        M-->>S: Services disponibles
    end
```

La commande `Test-Stack.ps1` attend la première collecte et les règles Prometheus avant les requêtes des panneaux. Le fichier `.gateway/stack.json` contient les identifiants des processus gérés. Les scripts vérifient les marqueurs de LiteLLM et de la supervision ainsi que le PID de PostgreSQL. Un second démarrage est refusé. Un arrêt sans pile déclarée ne fait rien.

## Contrôles et incidents

| Symptôme | Action |
|---|---|
| Démarrage refusé | Vérifier les ports avec `Get-NetTCPConnection -State Listen` et les marqueurs dans `.gateway`. Ne pas terminer un processus inconnu. |
| RAM insuffisante | Suspendre les essais. Lancer en mode léger après avoir retrouvé 3 Gio libres. Les tests de charge s’arrêtent sous 2 Gio et le seuil critique des agents est 1 536 Mio. |
| HTTP 401 ou 403 | Vérifier l’identité, la révocation et l’alias autorisé. Relire le [guide IAM](iam-and-virtual-keys.md). |
| HTTP 429 | Contrôler le plafond RPM, le budget TPM et la concurrence. Une requête trop longue peut rester refusée après une minute. |
| HTTP 5xx | Contrôler Ollama, LiteLLM et PostgreSQL séparément. Vérifier les événements sans afficher les contenus ou les clés. |
| Prisma indisponible | Vérifier `postgresql.py check`, les migrations et le moteur. En cas d’échec persistant, arrêter puis relancer la pile. |
| Panne de supervision | Vérifier les deux cibles, les six règles et les sondes. Consulter le [guide des alertes](alerting-runbook.md). |
| Marqueur incohérent | Comparer les PID au processus et au port. Préserver les fichiers de diagnostic jusqu’à identification de l’instance. |

Les contrôles IAM et les exercices de panne peuvent modifier les compteurs. Les mesures de capacité doivent utiliser une campagne séparée. Les clients MCP fonctionnent par session et n’écoutent sur aucun port.

## Arrêt, sauvegarde et reprise

```powershell
.\scripts\Stop-Stack.ps1
.\scripts\Start-Stack.ps1
.\scripts\Test-Stack.ps1
```

L’arrêt contrôle d’abord la supervision, puis LiteLLM, PostgreSQL et l’instance Ollama seulement si elle a été lancée par la pile. Les modèles encore chargés doivent être déchargés avant l’arrêt de cette instance. La [procédure de résilience](resilience-testing.md) décrit les essais d’arrêt contrôlé. Pour ces exercices, lancer les services individuellement, car un redémarrage indépendant change les PID enregistrés par la pile.

Le [guide PostgreSQL](postgresql-integration.md) décrit les sauvegardes. Vérifier le catalogue et réaliser une [restauration isolée](resilience-testing.md#restauration-isolée) avant tout changement majeur. Les archives contiennent des données sensibles. Réserver leur stockage au dossier protégé sur D:. Les secrets DPAPI et la base Grafana nécessitent une procédure de récupération distincte. Prometheus applique une rétention de trois jours ou 1 Gio. Les historiques de benchmark sont conservés dans Git.

## Mise à jour et incident de sécurité

Vérifier la révision, les empreintes des dépendances, les résultats GitHub Actions et les changements de schéma avant une mise à jour. Créer un environnement de test séparé, puis régénérer Prisma et contrôler la base. Garder la version validée disponible jusqu’à la fin de la recette. En cas d’exposition d’une clé, interrompre les essais, révoquer ou faire tourner l’identité concernée et vérifier le refus de l’ancienne clé. Inspecter les journaux et artefacts sans recopier la valeur. Voir la [politique de sécurité](../security/SECURITY.md).
