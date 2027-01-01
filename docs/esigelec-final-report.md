# Rapport final de préparation ESIGELEC

**Candidat v1.1.0-rc.1 · 1er janvier 2027.** Les sept PR ont été fusionnées
dans l’ordre prévu. La révision intégrée et contrôlée est
[`2f723da8a3f0e10059d113604622a5a75f3265a3`](https://github.com/farah-ben-harb/localvibecoding/commit/2f723da8a3f0e10059d113604622a5a75f3265a3).
La branche documentaire du candidat complète cette révision. La qualification
institutionnelle reste à effectuer après accord de l’école.

## Intégration et traçabilité

Après chaque fusion, la branche suivante a été comparée à sa dépendance et
à `main`. Les fichiers du diff correspondaient aux changements attendus.
Les commits de fusion conservent les deux parents. L’arbre intégré correspond
à celui du commit de tête contrôlé pour chaque PR. Les branches ont été
conservées. L’avance rapide de `main` a ramené l’écart avec `origin/main` à zéro.

| PR | Tête approuvée | Fusion | Contrôles de la tête | CI après fusion |
| --- | --- | --- | --- | --- |
| [#24](https://github.com/farah-ben-harb/localvibecoding/pull/24) | `19ed63a` | `6d2bda0` | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53127302606) | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53162889260) |
| [#37](https://github.com/farah-ben-harb/localvibecoding/pull/37) | `23e2adf` | `ed6f8d8` | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53129826402) | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53163399606) |
| [#38](https://github.com/farah-ben-harb/localvibecoding/pull/38) | `b0c5b23` | `2a9d467` | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53130210810) | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53163832898) |
| [#39](https://github.com/farah-ben-harb/localvibecoding/pull/39) | `1fb53f7` | `47b7922` | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53130882085) | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53164231872) |
| [#40](https://github.com/farah-ben-harb/localvibecoding/pull/40) | `360a79e` | `067f493` | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53132058445) | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53164730229) |
| [#41](https://github.com/farah-ben-harb/localvibecoding/pull/41) | `ccaffb9` | `9dd4d97` | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53132623837) | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165205950) |
| [#42](https://github.com/farah-ben-harb/localvibecoding/pull/42) | `934e4c4` | `2f723da` | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53133161378) | [CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165756583) |

La [fusion #41](https://github.com/farah-ben-harb/localvibecoding/pull/41) a aussi déclenché les recettes
[HTTPS](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165206070),
[quotas](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165206040) et
[restauration](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165206004). Les trois ont réussi.
Les recettes spécialisées ont été relancées sur la révision finale après
la fusion documentaire #42.

## Contrôles finaux sur main

| Périmètre | Résultat observé | Exécution |
| --- | --- | --- |
| CI générale | 105 tests Windows, 60 tests portables et 50 tests du portail sur chacun des deux systèmes. Aucun échec. Ruff, Bandit, Gitleaks, actionlint, promtool et pip-audit réussis. | [Lab CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165756583) |
| HTTPS | Deux générations, SSE progressif, contrôle d’accès étudiant, refus RBAC et CSRF 403, rotation, ancienne clé 401, quotas 429, panne Redis 503 et révocation. | [HTTPS](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165815448) |
| Quotas | Deux workers, RPM et TPM maintenus après rotation et redémarrage, 429 en concurrence, 503 en panne Redis. Retour à 200 à la fenêtre suivante. | [Quotas](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165819421) |
| Restauration | Une ligne PostgreSQL, mode SQLite et trois entrées Redis dont un compteur à 5. Refus de la reprise avec un nombre incorrect. Vérification des unités systemd et tests OIDC fictifs. | [Restauration](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165823588) |

Le fournisseur déterministe a reçu 13 générations pour la recette de quotas,
dont 8 pour la première identité et 5 pour la seconde. Les agrégats du portail
concordent. Les requêtes refusées ont produit zéro appel de génération. Les
trois recettes ont terminé avec zéro port résiduel. Les clés temporaires ont
été révoquées. Les contrôles de secrets ont réussi sur les éléments examinés.
Les rapports d’exécution expurgés ont une rétention de sept jours.

## Périmètre des agents

La [recette CPU antérieure](portal-e2e-ubuntu.md) avec Qwen3 1.7B
détermine le statut des agents. **Claude Code CLI** a réussi la réponse
courte, la validation de la fonction et l’appel MCP en lecture seule.
**OpenCode reste expérimental**. Les deux contrôles de contenu ont échoué
malgré HTTP 200 lors de la dernière exécution. Le calcul a réussi une fois
puis échoué à profil identique. Le [résultat négatif](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52950874509)
et le [protocole de requalification](portal-e2e-machine5.md) sont conservés.
Les recettes finales ont utilisé un fournisseur déterministe sans poids IA.

## Cohérence technique

Le [profil institutionnel](esigelec-architecture.md) prévoit deux noms
HTTPS sur 443. FastAPI conserve les sessions et droits dans SQLite avec un
seul processus. PostgreSQL est dédié à LiteLLM. Redis TLS avec AOF assure la
coordination. Le relais d’administration et le worker sont les seuls services
du profil qui reçoivent la clé maître. L’[ADR 0018](adr/0018-ubuntu-deployment.md)
décrit cette disposition. La migration du portail vers PostgreSQL reste une
évolution distincte. Les [ADR](adr/0020-esigelec-acceptance.md) et la
[matrice de recette](esigelec-acceptance.md) explicitent les limites.

## Opérations restantes sur la machine 5

1. Obtenir les accords, le créneau, les droits et les paramètres réseau,
   identité, stockage et sécurité. Identifier les responsables de reprise.
2. Inventorier CPU, RAM, stockage, GPU, VRAM, pilotes, CUDA, services,
   ports, versions et modèles déjà disponibles. Vérifier la réserve de 4 Gio.
3. Choisir les poids autorisés avec LLMFit. Vérifier les licences, empreintes,
   quantification, contexte, compatibilité vLLM et prise en charge des outils.
   Préparer le verrou du moteur et les binaires Prisma adaptés.
4. Valider les deux DNS, la chaîne TLS, la segmentation IPv4 et IPv6,
   les sorties autorisées, les comptes de service et la distribution des secrets.
5. Exécuter le [diagnostic et l’installation Ubuntu](ubuntu-deployment.md).
   Vérifier PostgreSQL, les migrations, Redis TLS, AOF, les admissions,
   le moteur, le worker, les relais, FastAPI et Nginx.
6. Configurer l’émetteur OIDC de l’école. Associer les sujets, tester rôles,
   sessions, départs, révocation, isolation, refus et rotation sur comptes pilotes.
7. Installer la supervision, vérifier les métriques GPU et les notifications.
   Tester la restauration sur volumes distincts, la reprise et le retour arrière.
8. Qualifier Claude Code et MCP sur le modèle choisi. Rejouer séparément
   les contrôles de contenu OpenCode. Vérifier le trafic et les statistiques.
9. Approuver les seuils puis exécuter la [campagne](esigelec-load.md) à
   1, 5, 10, 15, 20, 25 et 30 étudiants. Relever qualité, TTFT, latence,
   débit, GPU, mémoire et erreurs. Arrêter au premier échec bloquant.
10. Révoquer les clés temporaires, fermer les profils, préserver les preuves
    expurgées et faire approuver la capacité avant ouverture.

Aucune connexion SSH à l’ESIGELEC, aucun déploiement distant et aucune
modification des services permanents du PC pendant cette préparation.
Le [dossier institutionnel](esigelec-readiness.md) détaille les autorisations.
