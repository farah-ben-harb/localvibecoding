# Phase 11 bis — Qualification des quotas avec fournisseur déterministe

[Issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23) · [PR #24](https://github.com/farah-ben-harb/localvibecoding/pull/24) · [Protocole](portal-integration-acceptance.md)

## Essais Windows du 30 décembre 2026

La [qualification Ubuntu](portal-quota-ci.md) a ensuite confirmé les limites après rotation et détecté la perte des compteurs au redémarrage.

**Qualification interrompue par le seuil mémoire.** Les deux tentatives sous Windows 11 ont été arrêtées avant toute création de clé. Le fournisseur a reçu zéro requête. Le comportement des quotas réels et leur maintien après rotation restent à établir. La mise en service partagée reste bloquée.

| Exécution locale | Départ | Minimum | Dernière étape | Clôture |
|---|---:|---:|---|---|
| `portal-trial-5mu43xik.json` | 5 277 Mio | 4 062 Mio | 286 migrations appliquées, démarrage de LiteLLM | Délai d’arrêt de 25 s dépassé, terminaison du seul processus enfant de recette |
| `portal-trial-n6l138te.json` | 5 042 Mio | 3 912 Mio | Initialisation de PostgreSQL | Arrêt avant démarrage du proxy |

Les traces expurgées restent dans `artifacts/`, hors Git. Les six ports étaient libres après chaque arrêt. Les répertoires de données temporaires ont été supprimés. Le seuil de 4 096 Mio reste actif avec échantillonnage toutes les 250 ms. Le lanceur interrompt désormais l’initialisation d’un enfant de recette dès le signal d’insuffisance mémoire. La [recette administrative antérieure](portal-admin-recipe-report.md) couvre le cycle des clés et les contrôles de propriété.

## Contrôles hors ligne

Les 41 tests du portail et les huit tests de frontière et de comparaison ont réussi. Les tests sans socket couvrent l’activation explicite, les routes autorisées, les refus d’accès, le contrat du fournisseur, le seuil mémoire, la détection d’une transmission indue et les écarts de jetons par modèle. Ces tests vérifient le dispositif de mesure. Les codes ci-dessous sont les **résultats attendus** de l’essai sur LiteLLM 1.115.0.

## Protocole reproductible

Utiliser le [profil Windows et la préparation Prisma](portal-admin-recipe-report.md#reproduction-et-contrôle) dans le worktree isolé. Attendre une marge mémoire stable pour le cluster, le proxy et le portail. L’essai administratif précédent avait commencé avec 6 152 Mio disponibles et atteint un minimum de 4 503 Mio. La marge nécessaire varie avec l’activité du poste. Vérifier la disponibilité des ports avant toute relance.

```powershell
.venv312\Scripts\python.exe -X utf8 -m scripts.portal_recipe.trial --quotas
```

Le [lanceur](../scripts/portal_recipe/trial.py) utilise un cluster temporaire PostgreSQL 17.12 et des identités fictives. Les écoutes sont limitées à `127.0.0.1`. Le portail HTTPS 8766 communique avec le canal administratif HTTPS 4102. Seule l’entrée 4103 transmet les requêtes synthétiques à LiteLLM 4101. Le [fournisseur déterministe](../scripts/portal_recipe/fixture.py) sur 11436 répond avec 8 jetons d’entrée et 24 de sortie, soit 32 au total. Il ne charge aucun modèle. Les alias du catalogue pointent vers `fixture-small` et `fixture-large`.

Sans `--quotas`, les deux routes de génération restent fermées. Avec cette option, l’entrée des agents accepte uniquement les charges synthétiques prévues, sans streaming, avec une clé émise pour l’essai. Le proxy exige une preuve privée par exécution. Le fournisseur exige son propre titre d’accès. Les requêtes HTTP représentent les deux protocoles des agents. Les exécutables Claude Code et OpenCode et le moteur Qwen restent hors périmètre.

## Matrice de qualification

Le [scénario](../scripts/portal_recipe/quotas.py) enregistre pour chaque requête le statut et la variation du nombre d’appels au fournisseur. Une réponse 200 doit correspondre à un appel, tout refus à zéro appel. Les limites par identité et par clé sont relues avant les essais.

| Contrôle | Conditions | Critère attendu |
|---|---|---|
| Modèles | B autorisé uniquement sur le 1.7B, demande du 4B par les deux routes | 401 ou 403 sans appel au fournisseur |
| RPM et cumul | A à 3 RPM et 2 048 TPM, même clé sur `/v1/messages` et `/v1/chat/completions`, deux alias | Trois 200 puis 429 |
| TPM et isolation | B à 30 RPM et 64 TPM après saturation de A | Deux 200, 64 jetons cumulés, puis 429 |
| Rotation | Révocation et émission par le portail dans la même minute, avant écoulement de 60 s | Ancienne clé refusée, nouvelle clé toujours à 429 pour chaque limite |
| Concurrence | Après renouvellement de la fenêtre, maintien de la première requête au fournisseur, seconde requête sur la même clé | Seconde requête à 429 pendant le chevauchement, première à 200 |
| Redémarrage | B atteint à nouveau 64 TPM. Redémarrage du seul proxy avec le même cluster et la même clé | Comparer les refus avant et après. Une nouvelle admission dans la fenêtre indique une perte de compteur. |
| Statistiques | Lecture de `/user/daily/activity` et des trois tableaux de bord après consolidation | Concordance par identité, modèle, jour UTC, requêtes, erreurs et jetons. Croisement avec les réponses du fournisseur. |

Un changement de minute pendant les contrôles de rotation ou de redémarrage invalide la comparaison. Les compteurs journaliers ne servent pas à déduire le solde de la fenêtre de débit. La procédure termine par révocation, contrôle des clés résiduelles et fermeture des services.

## Décision de sécurité

Une admission après rotation dans la même fenêtre constitue un défaut bloquant. Si elle est observée, la correction proposée consiste à appliquer un compteur commun à l’identité stable, indépendant des clés et des deux routes. Réserver atomiquement la requête et les jetons avant transmission, puis ajuster le débit selon l’usage confirmé. Conserver l’état de la fenêtre sur un stockage partagé persistant, refuser les admissions si ce stockage est indisponible et rejouer les contrôles après rotation et redémarrage. Cette solution conditionnelle reste à valider avant toute modification du laboratoire.

Les essais de bout en bout avec les agents et Qwen demandent un nouvel accord.
