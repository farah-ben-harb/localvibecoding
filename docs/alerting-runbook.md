# Alertes locales et conduite à tenir

Ouvrir [les alertes Prometheus](http://127.0.0.1:9090/alerts) ou consulter `ALERTS{alertstate="firing"}`. Les règles s’évaluent toutes les 30 s. La condition doit persister pendant la durée indiquée après sa première détection. La fin de la condition résout l’alerte à l’évaluation suivante.

| Règle | Seuil et durée | Justification et action |
|---|---|---|
| `LabLowMemory` | RAM disponible < 2 Gio pendant 1 min | Marge avant le seuil critique de 1 536 Mio du banc. Suspendre les essais et contrôler la RAM avant de relancer. |
| `LabGpuBusy` | GPU > 90 % pendant 2 min | Écarte les pointes brèves. Vérifier la charge et les modèles actifs avec `ollama ps` et `nvidia-smi`. |
| `LabVramBusy` | VRAM utilisée > 90 % du total pendant 2 min | La MX350 dispose de 2 Gio. Vérifier l’occupation et libérer le modèle de test après son utilisation. |
| `LabServiceDown` | Service ou cible exporteur à 0 pendant 1 min | Tolère une brève interruption. Vérifier la cible, le port et l’ordre de démarrage. |
| `LabServerErrors` | Au moins 3 erreurs 5xx estimées sur 5 min pendant 1 min | Repère les erreurs répétées. Examiner la disponibilité du backend, puis les statuts de la passerelle. |
| `LabSlowInference` | Moyenne HTTP > 15 s et au moins 3 requêtes estimées sur 5 min pendant 2 min | Seuil initial de laboratoire pour distinguer un ralentissement soutenu d’un démarrage à froid isolé. Vérifier le chargement, le TTFT et la pression mémoire. |

Les seuils sont des choix d’exploitation. La moyenne inclut les refus HTTP et peut masquer un ralentissement si de nombreux refus sont rapides. Les données GPU manquantes ne déclenchent pas une saturation. Vérifier `lab_gpu_available` et la disponibilité de `nvidia-smi`. Les alertes sont locales, sans notification externe.

## Vérification sans charge

```powershell
$tool = 'D:\localvibecoding-lab\monitoring\prometheus\promtool.exe'
& $tool check config monitoring/prometheus/prometheus.yml
& $tool check rules monitoring/prometheus/alerts.yml
& $tool test rules monitoring/prometheus/alerts.test.yml
```

Les séries simulées couvrent les six déclenchements, les délais de maintien et les cas normaux. Une réponse 401 répétée ne compte pas comme erreur serveur. Pour vérifier l’indisponibilité réelle, démarrer la supervision avant LiteLLM, observer le passage de `pending` à `firing` puis démarrer LiteLLM et vérifier la résolution. Un arrêt du collecteur Prometheus lui-même exige un contrôle externe à son processus.

[Tests de règles Prometheus](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
