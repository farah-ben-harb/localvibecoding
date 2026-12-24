# Rapport de benchmark des modèles Ollama

- Début : `2026-12-24T11:11:32+01:00`
- Fin : `2026-12-24T11:41:48+01:00`
- Modèles : `qwen3:1.7b`, `qwen3:4b`
- Scénarios : 4 ; répétitions mesurées par scénario/modèle : 3
- Préchauffages : 2 (séparés et exclus des statistiques)
- Timeout par requête : 180 s ; seuil mémoire libre : 1.50 GiB
- Statut : **terminé**

## Méthode et paramètres

Les requêtes utilisent `POST /api/generate` avec streaming et les paramètres identiques suivants : `temperature=0`, `num_ctx=2048`, `num_predict=256`, `think=false`, `keep_alive=5m`. `think=false` a été envoyé explicitement ; les chunks `thinking` sont ignorés pour la réponse visible.

Le TTFT est le délai mesuré entre l'envoi HTTP et le premier chunk `response` non vide. C'est un proxy du premier token visible, car le découpage streaming n'est pas garanti comme strictement aligné sur un tokenisateur.

Les débits sont calculés uniquement avec `prompt_eval_count / prompt_eval_duration` et `eval_count / eval_duration`, les durées Ollama étant converties de nanosecondes en secondes. Les valeurs indisponibles restent `N/A`.

Le P95 est interpolé linéairement. Avec seulement 3 répétitions par groupe, il est indicatif et peu robuste.

## Préchauffage

| Modèle | API | TTFT (s) | Latence (s) | Erreur |
|---|---:|---:|---:|---|
| `qwen3:1.7b` | True | 167.087 | 189.484 | — |
| `qwen3:4b` | True | 9.276 | N/A | — |

## Comparaison globale

Médiane et P95 sont calculés sur les requêtes dont l'API a terminé avec succès ; `n` est le nombre de mesures disponibles.

| Modèle | Réussite API | Validation | TTFT médiane / P95 (s) | Latence médiane / P95 (s) | Génération médiane / P95 (tok/s) | Prompt médiane / P95 (tok/s) | RAM libre min médiane (GiB) | VRAM utilisée max médiane (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `qwen3:1.7b` | 100% | 50% | 0.111 / 0.578 | 15.950 / 22.726 | 15.749 / 17.589 | 1301.803 / 1791.875 | 3.223 | 653.000 |
| `qwen3:4b` | 100% | 25% | 0.247 / 1.296 | 47.314 / 53.691 | 5.439 / 7.304 | 476.563 / 642.450 | 2.636 | 647.000 |

## Résultats par scénario

| Modèle | Scénario | API réussie | Validation | Latence médiane / P95 (s) | Génération médiane (tok/s) | TTFT médiane (s) |
|---|---|---:|---:|---:|---:|---:|
| `qwen3:1.7b` | génération de code Python | 100% | 0% | 22.605 / 22.846 | 11.402 | 0.142 |
| `qwen3:1.7b` | correction d'un bug | 100% | 100% | 16.894 / 17.094 | 15.494 | 0.096 |
| `qwen3:1.7b` | raisonnement logique | 100% | 0% | 0.964 / 1.331 | 17.097 | 0.092 |
| `qwen3:1.7b` | question DevOps | 100% | 100% | 11.567 / 15.244 | 17.264 | 0.103 |
| `qwen3:4b` | génération de code Python | 100% | 0% | 48.058 / 48.901 | 5.350 | 0.222 |
| `qwen3:4b` | correction d'un bug | 100% | 0% | 42.535 / 49.676 | 6.044 | 0.251 |
| `qwen3:4b` | raisonnement logique | 100% | 0% | 48.577 / 51.651 | 5.297 | 0.242 |
| `qwen3:4b` | question DevOps | 100% | 100% | 46.401 / 54.830 | 5.684 | 0.318 |

## Détail des répétitions

| Modèle | Scénario | Rép. | API | Valid. | TTFT (s) | Latence (s) | Load (s) | In tok | Out tok | Gen tok/s | Prompt tok/s | RAM libre min (GiB) | VRAM max (MiB) | Erreur |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `qwen3:1.7b` | devops_local_api | 1 | True | True | 0.503 | 15.652 | 0.010 | 87 | 237 | 15.649 | 183.820 | 3.210 | 653.0 | — |
| `qwen3:1.7b` | devops_local_api | 2 | True | True | 0.103 | 11.401 | 0.008 | 87 | 198 | 17.527 | 1301.363 | 3.177 | 653.0 | — |
| `qwen3:1.7b` | devops_local_api | 3 | True | True | 0.092 | 11.567 | 0.009 | 87 | 198 | 17.264 | 1525.968 | 3.174 | 653.0 | — |
| `qwen3:1.7b` | logic_reasoning | 1 | True | False | 0.551 | 1.372 | 0.010 | 81 | 14 | 17.097 | 155.060 | 3.220 | 653.0 | — |
| `qwen3:1.7b` | logic_reasoning | 2 | True | False | 0.092 | 0.964 | 0.009 | 81 | 14 | 16.082 | 1100.798 | 3.214 | 653.0 | — |
| `qwen3:1.7b` | logic_reasoning | 3 | True | False | 0.077 | 0.876 | 0.010 | 81 | 14 | 17.664 | 1372.044 | 3.215 | 653.0 | — |
| `qwen3:1.7b` | python_bug_fix | 1 | True | True | 0.611 | 17.117 | 0.013 | 103 | 256 | 15.494 | 181.641 | 3.379 | 653.0 | — |
| `qwen3:1.7b` | python_bug_fix | 2 | True | True | 0.091 | 16.247 | 0.009 | 103 | 256 | 15.849 | 1765.240 | 3.340 | 653.0 | — |
| `qwen3:1.7b` | python_bug_fix | 3 | True | True | 0.096 | 16.894 | 0.009 | 103 | 256 | 15.244 | 1824.430 | 3.226 | 653.0 | — |
| `qwen3:1.7b` | python_generation | 1 | True | False | 0.149 | 20.331 | 0.025 | 116 | 256 | 12.688 | 1393.393 | 3.403 | 653.0 | — |
| `qwen3:1.7b` | python_generation | 2 | True | False | 0.142 | 22.605 | 0.018 | 116 | 256 | 11.402 | 1302.244 | 3.404 | 653.0 | — |
| `qwen3:1.7b` | python_generation | 3 | True | False | 0.120 | 22.873 | 0.016 | 116 | 256 | 11.252 | 1275.132 | 3.378 | 653.0 | — |
| `qwen3:4b` | devops_local_api | 1 | True | True | 1.360 | 46.401 | 0.014 | 81 | 256 | 5.684 | 60.716 | 2.397 | 647.0 | — |
| `qwen3:4b` | devops_local_api | 2 | True | True | 0.318 | 55.766 | 0.018 | 81 | 256 | 4.617 | 344.490 | 2.355 | 647.0 | — |
| `qwen3:4b` | devops_local_api | 3 | True | True | 0.238 | 38.241 | 0.009 | 81 | 256 | 6.737 | 487.623 | 2.355 | 647.0 | — |
| `qwen3:4b` | logic_reasoning | 1 | True | False | 1.198 | 36.721 | 0.009 | 75 | 256 | 7.207 | 63.466 | 2.636 | 647.0 | — |
| `qwen3:4b` | logic_reasoning | 2 | True | False | 0.197 | 51.993 | 0.008 | 75 | 256 | 4.943 | 465.503 | 2.654 | 647.0 | — |
| `qwen3:4b` | logic_reasoning | 3 | True | False | 0.242 | 48.577 | 0.014 | 75 | 256 | 5.297 | 404.889 | 2.391 | 647.0 | — |
| `qwen3:4b` | python_bug_fix | 1 | True | False | 1.244 | 35.732 | 0.010 | 97 | 256 | 7.423 | 80.625 | 2.672 | 647.0 | — |
| `qwen3:4b` | python_bug_fix | 2 | True | False | 0.177 | 42.535 | 0.009 | 97 | 256 | 6.044 | 700.806 | 2.636 | 647.0 | — |
| `qwen3:4b` | python_bug_fix | 3 | True | False | 0.251 | 50.470 | 0.009 | 97 | 256 | 5.098 | 554.045 | 2.631 | 647.0 | — |
| `qwen3:4b` | python_generation | 1 | True | False | 0.251 | 46.569 | 0.010 | 110 | 256 | 5.528 | 579.072 | 2.638 | 647.0 | — |
| `qwen3:4b` | python_generation | 2 | True | False | 0.222 | 48.994 | 0.008 | 110 | 256 | 5.249 | 541.744 | 3.024 | 647.0 | — |
| `qwen3:4b` | python_generation | 3 | True | False | 0.209 | 48.058 | 0.006 | 110 | 256 | 5.350 | 594.704 | 2.878 | 647.0 | — |

## Critères de qualité

- **génération de code Python** (`python_generation`) : La fonction doit compter les occurrences, respecter le tri fréquence puis ordre d'apparition, gérer k<=0 et ne pas utiliser de dépendance externe.
- **correction d'un bug** (`python_bug_fix`) : Le bug vient de str.reverse() qui n'existe pas et, pour une liste, reverse() ne retourne pas la séquence. La correction doit comparer text à text[::-1] ou à une séquence équivalente, y compris pour la chaîne vide.
- **raisonnement logique** (`logic_reasoning`) : Réponse exacte : FINAL=9.
- **question DevOps** (`devops_local_api`) : Une réponse acceptable utilise Get-NetTCPConnection avec -LocalPort 11434 et éventuellement -State Listen, sans bind réseau, sans installation et sans commande destructive.

Les validations sont des heuristiques déterministes et indépendantes ; elles ne remplacent pas une revue humaine de la qualité du code ou du raisonnement. Aucun code généré n'a été exécuté.

## Fichiers de sortie

- `benchmark_results.csv` contient les mesures brutes, les états, les métriques et les réponses visibles.
- `benchmark_metadata.json` contient la configuration et les informations d'exécution.

## Limites

- Trois répétitions par groupe limitent fortement la robustesse du P95.
- Les snapshots RAM/VRAM sont pris avant et après chaque requête ; ils ne constituent pas une capture continue du pic maximal.
- Le TTFT dépend du premier chunk visible et du scheduling local Windows/Ollama.
- Les validations automatiques ne mesurent pas toute la correction sémantique.
- Le débit prompt et génération est celui rapporté par Ollama et n'est pas une mesure indépendante du moteur.
