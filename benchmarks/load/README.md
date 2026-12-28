# Tests de charge locaux

Le [rapport de phase 9](../../docs/phase9-validation.md) décrit les mesures du 28 décembre 2026. La [méthode](../../docs/load-testing-methodology.md) précise les calculs et les seuils. Les [résultats CSV](results/results.csv), [agrégats JSON](results/results.json) et [graphiques](results/comparison.png) concernent la même campagne.

## Exécuter sur Windows

Utiliser l’environnement du projet et démarrer les services selon le [guide de supervision](../../docs/monitoring-installation.md). Vérifier que les deux cibles Prometheus sont actives, que le modèle secondaire est déchargé et qu’aucun agent ne travaille. Les dépendances directes du client sont `httpx==0.29.0` et `psutil==7.2.2`. Le profil Windows réutilise DPAPI et les scripts IAM du laboratoire.

```powershell
.\scripts\Test-Monitoring.ps1
.venv312\Scripts\python.exe benchmarks\load\load_runner.py --users 1 2 4 --duration 45 --timeout 30 --requests 5
```

Les valeurs par défaut figurent dans [scenarios.json](scenarios.json). Les paliers Windows sont des préfixes de la suite 1, 2, 4. Le client lance une requête de préchauffage séparée puis au maximum une requête simultanée par utilisateur. Chaque palier admet de nouveaux appels pendant la durée configurée, dans la limite du nombre demandé. Les appels déjà engagés peuvent finir après cette fenêtre, dans leur délai individuel.

Un fichier vide `.gateway/stop-load` demande l’arrêt depuis une autre console. La campagne se termine aussi en cas de réponse incorrecte, d’erreur ou de mémoire insuffisante. Le code de sortie est alors non nul. Conserver les mesures partielles et retirer le marqueur d’arrêt avant une nouvelle campagne. Les clés temporaires sont révoquées en sortie. Après interruption brutale, vérifier les copies DPAPI résiduelles et les clés en base avant toute reprise.

## Résultats et graphiques

Chaque exécution crée un dossier horodaté sous `.gateway`. Les agrégats sont réécrits à la fin de chaque palier. Le CSV contient les mesures individuelles et le JSON ajoute les paramètres, les seuils observés et les agrégats. Les sorties excluent les messages, réponses et clés. Le graphique utilise l’interpréteur local avec Matplotlib 3.10.9.

```powershell
python benchmarks\load\plot_results.py benchmarks\load\results\results.json
.venv312\Scripts\python.exe -m unittest discover -s tests -p test_load_runner.py
```

Remplacer le chemin JSON par celui de la campagne à visualiser. Pour les quotas volontaires, utiliser la [procédure IAM](../../docs/hardening-checklist.md) séparément. Le mode compatible vLLM est décrit dans le [protocole machine 5](../../docs/gpu-qualification-plan.md).
