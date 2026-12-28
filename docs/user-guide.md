# Utilisation du laboratoire

Les commandes s’exécutent depuis la racine du projet dans PowerShell. Le [guide d’installation](installation-guide.md) décrit les prérequis. Utiliser des données fictives et un seul agent à la fois.

## Choisir un mode

```powershell
.\scripts\Start-Stack.ps1 -Light
.\scripts\Test-Stack.ps1
```

Le mode léger démarre PostgreSQL, Ollama si nécessaire et LiteLLM. Le mode complet, obtenu sans `-Light`, ajoute l’exporteur, Prometheus et Grafana. Pour changer de mode, arrêter la pile puis redémarrer. Les deux modes vérifient le serveur MCP et les alias sans lancer d’inférence.

## Lancer les vérifications

| Option de `Test-Stack.ps1` | Action |
|---|---|
| Aucune | Santé, ports, base, modèles, MCP local et supervision si active |
| `-Inference` | Une requête Qwen3 1.7B en streaming avec une clé temporaire |
| `-Agents` | Un appel au résumé du projet par OpenCode puis Claude Code. La révision retournée est comparée à la fiche approuvée. |
| `-GitHub` | Cinq lectures de métadonnées publiques. Les paramètres `-Issue` et `-PullRequest` indiquent les références. |
| `-Quotas` | Contrôles IAM, isolation des clés, dépassement et vérification après une minute |

```powershell
.\scripts\Test-Stack.ps1 -Inference -GitHub -Agents
.\scripts\Test-Stack.ps1 -Quotas
```

Les agents de recette utilisent le 1.7B avec une identité temporaire. Le test vérifie l’appel d’outil et la réponse grâce aux événements techniques. Un client peut obtenir un HTTP 200 et échouer à restituer la révision. Dans ce cas, le contrôle échoue. Le [guide MCP](mcp-installation.md) décrit les autres outils.

## Utiliser les profils permanents

Le [profil OpenCode](agents/opencode.md) utilise le 1.7B. Le [profil Claude Code](agents/claude-code.md) utilise le 4B, plus exigeant en mémoire. Les deux profils nécessitent des clés préalablement créées. Vérifier la RAM avant chaque scénario.

```powershell
.\scripts\Start-OpenCode.ps1 generation
.\scripts\Start-ClaudeCode.ps1 generation
```

Les scripts utilisent des espaces de travail isolés. Les résultats des agents et les fichiers de session sont locaux. Les modèles peuvent produire des réponses incorrectes. Examiner le verdict et les fichiers avant de réutiliser un résultat.

## Consulter la supervision

Après un démarrage complet, consulter les [alertes Prometheus](http://127.0.0.1:9090/alerts). Pour se connecter à [Grafana](http://127.0.0.1:3000/), suivre la procédure de [choix du mot de passe](monitoring-installation.md#accéder-aux-tableaux-de-bord). Les tableaux affichent les données de la dernière heure. La collecte s’effectue toutes les 30 s.

## Arrêter

```powershell
ollama ps
.\scripts\Stop-Stack.ps1
```

Si le test a chargé le 1.7B et qu’aucun autre client ne l’utilise, le décharger avec `ollama stop qwen3:1.7b`. L’arrêt préserve une instance Ollama déjà présente avant le démarrage. Voir le [guide d’exploitation](operations-runbook.md) pour les incidents.
