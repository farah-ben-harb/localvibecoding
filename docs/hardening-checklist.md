# Contrôles de sécurité du laboratoire

Les tests utilisent uniquement des identités temporaires et des données fictives. Les résultats datés figurent dans le [rapport](phase9-validation.md).

## Avant la campagne

- [ ] Vérifier les écoutes locales sur 11434, 4000, 5432, 3000, 9090 et 9108. Vérifier les processus propriétaires et l’absence de services étrangers sur les ports de test 11435 et 55432.
- [ ] Confirmer que le profil PostgreSQL utilise SCRAM, que les ACL du répertoire D: et de `.gateway` restent restrictives et que les secrets sont sous DPAPI.
- [ ] Vérifier la disponibilité des cibles et le refus de l’accès anonyme à Grafana. Contrôler les labels de l’exporteur et l’absence de clé maître dans Prometheus.
- [ ] Contrôler le modèle actif, les quotas, le verrou de campagne et les seuils mémoire. Ne lancer aucun autre agent.

## IAM et accès locaux

```powershell
.venv312\Scripts\python.exe scripts\postgresql.py check
.\scripts\Test-Monitoring.ps1
.venv312\Scripts\python.exe scripts\load_iam.py
.venv312\Scripts\python.exe scripts\mcp_check.py
```

- [ ] Attendre les refus 401 sans clé et avec clé invalide. Vérifier 403 pour l’alias interdit et 401 pour les routes de création, suppression et modification de clés avec une clé virtuelle.
- [ ] Vérifier 401 sur les métriques natives pour une clé virtuelle. L’exporteur local transmet uniquement des compteurs bornés. Les processus du même compte peuvent consulter ces données.
- [ ] Tester deux clés à 1 RPM et une troisième à 1 TPM. Contrôler l’isolation, les retours HTTP à 30 s et après une minute, puis la révocation. Les quotas permanents restent en place.
- [ ] Exiger les refus de traversée de chemin, de dépôt non autorisé et d’argument invalide du serveur MCP. La sonde locale n’effectue aucune requête GitHub.
- [ ] Vérifier les paramètres de streaming. Le proxy accepte uniquement un booléen pour `stream` et le champ booléen `include_usage` dans `stream_options`. Les restrictions de modèle, d’outils et de taille restent actives.

## Après la campagne

- [ ] Vérifier que les fichiers DPAPI temporaires et les clés `phase9-` ont disparu. En cas d’interruption, conserver les copies chiffrées jusqu’à confirmation de la révocation.
- [ ] Vérifier les profils permanents via la liste des modèles. Contrôler la configuration standard, l’arrêt des instances de test, la mémoire et l’état initial des services.
- [ ] Contrôler les fichiers suivis, les journaux, les sorties des modèles et les artefacts. Rechercher les secrets connus et les motifs de jetons sans afficher les valeurs. Relire le diff et vérifier les empreintes des fichiers publiés.
- [ ] Exécuter `git diff --cached --check`, `uv pip check --python .venv312\Scripts\python.exe` et la suite de tests avant chaque commit. Garder les archives PostgreSQL et les fichiers d’audit hors Git.

Le contrôle par motifs est partiel. Les restrictions d’accès locales ne constituent pas une isolation entre processus du même utilisateur. Les données de production, la base active et les services tiers restent hors du périmètre des simulations.
