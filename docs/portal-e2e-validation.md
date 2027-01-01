# Phase 11 quater — Portail, agents et Qwen3 1.7B

[Issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23) · [PR #24](https://github.com/farah-ben-harb/localvibecoding/pull/24) · [ADR 0014](adr/0014-portal-local-runtime.md)

**Recette Windows suspendue au diagnostic.** La [suite sur Ubuntu](portal-e2e-ubuntu.md) documente les essais avec les deux clients et le modèle réel.

Lors du diagnostic Windows, la qualification Ubuntu employait les API réelles du portail, de LiteLLM, de PostgreSQL et de Redis avec un fournisseur déterministe. Les résultats d’inférence des deux CLI avec Qwen restaient à mesurer.

## Diagnostic du 31 décembre 2026

Windows x64, Python 3.12, LiteLLM 1.115.0. Le diagnostic a lu les métadonnées Ollama sur `127.0.0.1:11434` via `GET /api/tags` et `GET /api/ps`. Le modèle `qwen3:1.7b` est présent (1 359 293 444 octets). Aucun modèle chargé aux deux relevés. PostgreSQL, le moteur Prisma et OpenCode 2.6.3 étaient disponibles. Le CLI Claude Code et un binaire Redis compatible TLS dédié manquaient. Les ports de recette étaient libres.

| Heure UTC | RAM totale (Mio) | Disponible (Mio) | Plancher (Mio) | Admission (Mio) | Verdict |
|---|---:|---:|---:|---:|---|
| 09:26:40 | 24 310 | 3 589 | 4 096 | 7 441 | Suspendue |
| 09:29:21 | 24 310 | 3 705 | 4 096 | 7 441 | Suspendue |

La marge initiale retenue ajoute 2 048 Mio pour les processus et le contexte à la taille du fichier modèle et au plancher. Cette estimation prudente ne mesure pas la mémoire réelle d’inférence. Le garde-fou surveille ensuite la RAM toutes les 250 ms, mémorise tout franchissement du plancher et interrompt les admissions. La commande `--e2e` a quitté avec le code 1 avant création du répertoire d’essai. Aucun démarrage local, téléchargement, prompt, appel MCP ou changement de service permanent.

## Preuves CI

Le [premier essai du profil partagé](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52938968142) sur `f6cf5ec` a démarré avec 14 566 Mio disponibles et atteint un minimum de 12 492 Mio. Le rapport expurgé atteste 13 générations, 18 entrées restaurées, le rejet de l’ancien identifiant Redis et deux refus 503 pendant la panne. La concordance des tableaux de bord porte sur 13 réponses. Les anciennes clés ont reçu 401 et les limites ont survécu à la rotation (429). Aucun port résiduel, aucune fuite détectée dans les journaux et la base du portail.

La [qualification Ubuntu](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52939962164) du commit `cc01f51` a répondu 200 aux vérifications et configurations des deux agents pour la même clé. La [trace expurgée](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52939962164/artifacts/18319996659) donne 14 684 Mio au départ et 12 603 Mio au minimum. Les 11 refus 429, les 3 refus 503 et les 2 refus 403 ont entraîné zéro appel au fournisseur. Les clés remplacées puis les clés révoquées ont reçu 401. Le nettoyage a laissé zéro clé et zéro port de recette. Les 15 tests de frontière ont réussi.

Les trois tableaux concordent sur 13 réponses, 104 jetons d’entrée et 312 de sortie synthétiques. Les deux alias du fournisseur déterministe représentent 12 réponses pour le petit modèle et une pour le grand. Le profil Ollama local autorise uniquement `local-qwen-1.7b`. La [CI générale](https://github.com/farah-ben-harb/localvibecoding/actions/runs/52939968551) a validé 96 tests Windows, 58 tests portables, 41 tests du portail par plateforme et les contrôles de sécurité.

Les [résultats 11 bis](portal-quota-ci.md) et [11 ter](portal-redis-validation.md) restent disponibles avec leurs révisions et leurs mesures. Les preuves de CI ne contiennent ni prompts, ni clés, ni sorties brutes.

## Parcours à vérifier sur la cible

| Étape | Critère de réussite | Preuve disponible |
|---|---|---|
| Session étudiant et émission | Session HTTPS, identité synchronisée, clé unique, réponse `no-store` | Ubuntu, HTTP 200 |
| Assistant Claude Code | Vérification du modèle et configuration de l’entrée 4103 | Contrat HTTP en CI |
| Prompt court | Réponse exacte `OK` par `/v1/messages` | En attente de Qwen |
| Programmation | Fonction `double(x)` correcte, contrôle syntaxique sans exécution | Validateur testé hors ligne |
| MCP | Un seul appel stdio `get_number`, résultat 37, aucun outil d’écriture | En attente du CLI |
| OpenCode | Même clé, réponse `OK` par `/v1/chat/completions` | Contrat HTTP en CI |
| Quotas et consommation | Limites 8 RPM et 32 768 TPM relues, cumul des deux routes sous la même identité | Quotas et rotation qualifiés sur Ubuntu avec profils de test |
| Tableau de bord | Comptage des réponses et jetons, égalité avec les agrégats LiteLLM | Ubuntu, 13 réponses |
| Rotation | Ancienne clé refusée, nouvelle clé autorisée sur `GET /v1/models` | Ubuntu, 401 puis 200 |
| Révocation | Refus de la dernière clé et absence de clé résiduelle | Ubuntu, 401 |

## Reprise locale

Utiliser le clone indépendant et son environnement `.venv312`. Préparer les exécutables contrôlés et vérifiés de Claude Code et Redis dans `artifacts/clients/claude.exe` et `artifacts/clients/redis-server.exe`. Le CLI Claude Code du répertoire dédié `.gateway/claude` est aussi reconnu. Claude Desktop est distinct du CLI. Le serveur Redis doit accepter les ACL, TLS, AOF et les commandes de coordination de la version qualifiée. Le lanceur ne télécharge aucun composant. Vérifier l’isolement réseau des clients et l’intégrité des binaires avant le démarrage.

```powershell
.venv312/Scripts/python.exe -m scripts.portal_recipe.e2e
```

Le diagnostic seul renvoie un JSON expurgé et quitte avec le code 1 en présence d’un blocage. Une fois les prérequis satisfaits, la commande suivante rejoue le diagnostic avant toute création de service.

```powershell
.venv312/Scripts/python.exe -m scripts.portal_recipe.trial --e2e
```

Le cluster PostgreSQL 55433 et Redis TLS 46379 sont éphémères. Le portail HTTPS 8766 conserve sa base SQLite de recette. Le canal administratif 4102 et l’entrée des agents 4103 accèdent au worker 4101. Le profil cible uniquement Ollama local. Les clients utilisent des profils temporaires, des commandes sans interpréteur et une clé fournie par variable d’environnement. Le lanceur attend la fin de chaque processus avant de lancer le suivant. L’assistant est vérifié via son API et ses instructions sont comparées aux modèles locaux. Aucune commande issue du navigateur n’est exécutée.

Le rapport `artifacts/portal-trial-*.json` reste hors Git. Contrôler les codes HTTP, la consommation, le minimum mémoire, la révocation et les ports résiduels. En cas d’arrêt mémoire, le lanceur privilégie la fermeture immédiate et la destruction du cluster temporaire. Vérifier la libération du modèle avec `GET /api/ps` sans intervenir sur le service Ollama partagé.

La recette complète exige les deux CLI, les réponses Qwen, l’appel MCP et la concordance des statistiques en situation réelle. La phase 12 attend une validation distincte.
