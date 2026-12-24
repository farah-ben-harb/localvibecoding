# Benchmark des modèles Ollama

Ce benchmark utilise uniquement la bibliothèque standard Python et l'API native Ollama `POST /api/generate` en streaming.

## Exécution

Depuis la racine du dépôt :

```powershell
python benchmarks/models/benchmark_runner.py
```

Les valeurs par défaut sont les modèles `qwen3:1.7b` puis `qwen3:4b`, quatre scénarios et trois répétitions par scénario/modèle. Chaque modèle est préchauffé séparément et arrêté avant de passer au suivant. Les réponses générées sont analysées par des validateurs déterministes mais jamais exécutées.

Paramètres d'une requête :

- `stream=true`
- `temperature=0`
- `num_ctx=2048`
- `num_predict=256`
- `think=false`
- `keep_alive=5m` pendant le groupe de mesures

Les résultats sont écrits dans `benchmarks/models/results/` :

- `benchmark_results.csv` : mesures brutes et réponses visibles ;
- `benchmark_report.md` : synthèse, médianes, P95, détails et limites ;
- `benchmark_metadata.json` : paramètres et métadonnées d'exécution.

Le runner arrête les modèles ciblés entre les groupes, applique un timeout par requête et interrompt les mesures si la RAM libre passe sous le seuil configuré.
