# Lecture GitHub par MCP

Le seul dépôt autorisé est `farah-ben-harb/localvibecoding`. Le contrôle de visibilité du 28 décembre 2026 a indiqué **public**. La validation a utilisé des requêtes anonymes. Le client REST ne lit ni la configuration GitHub CLI ni les jetons d’environnement. GitHub limite les requêtes anonymes par adresse IP. [Limites REST GitHub](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)

## Routes autorisées

Le [client](../mcp_servers/github.py) utilise uniquement HTTPS et la méthode GET sur `api.github.com`. Le préfixe est `/repos/farah-ben-harb/localvibecoding`. La version de l’API demandée est `2022-11-28`. Les redirections sont refusées. Aucune URL provenant d’un résultat n’est suivie.

| Lecture | Suffixe | Permission si dépôt privé |
|---|---|---|
| Dépôt | Aucun | Metadata en lecture |
| Issues | `/issues` et `/issues/{number}` | Issues en lecture |
| Pull requests | `/pulls` et `/pulls/{number}` | Pull requests en lecture |

Les listes utilisent une seule page, avec `state` parmi `open`, `closed` ou `all` et `limit` de 1 à 5. Les valeurs par défaut sont `open` et 3. Les PR présentes dans la liste des issues sont écartées. La liste peut donc être plus courte que la limite. Le nombre d’éléments ouverts du dépôt inclut les PR. [Dépôts](https://docs.github.com/en/rest/repos/repos#get-a-repository) · [Issues](https://docs.github.com/en/rest/issues/issues#list-repository-issues) · [Pull requests](https://docs.github.com/en/rest/pulls/pulls#list-pull-requests)

La commande suivante vérifie les cinq routes après la découverte des sept outils. Elle n’affiche que les statuts et durées.

```powershell
.venv312\Scripts\python.exe scripts/mcp_check.py --github --issue 9 --pr 8
```

## Accès privé facultatif

Si le dépôt devient privé, la propriétaire doit créer un jeton personnel à granularité fine. Limiter sa portée au seul dépôt autorisé, choisir une expiration courte et accorder uniquement les permissions en lecture nécessaires. Les outils actuels ne lisent pas le contenu distant des fichiers. La permission Contents est donc inutile. Aucun droit d’écriture ou d’administration. [Gestion des jetons GitHub](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)

Dans un terminal interactif local, saisir le jeton uniquement à l’invite masquée. La copie chiffrée est stockée sous `.gateway/mcp-github.secret` avec DPAPI. Le client privé est activé explicitement. Les lanceurs d’agents utilisent le mode public. Un jeton manquant ou invalide bloque l’accès privé sans repli.

```powershell
.venv312\Scripts\python.exe scripts/mcp_token.py store
.venv312\Scripts\python.exe scripts/mcp_check.py --private --issue 9 --pr 8
```

## Révocation

1. Fermer les sessions qui utilisent le serveur. Dans les paramètres GitHub, ouvrir les jetons à granularité fine et supprimer le jeton dédié. La suppression distante invalide l’accès.
2. Supprimer la copie locale avec la commande ci-dessous. Cette action seule ne révoque pas le jeton distant.
3. Vérifier l’absence du fichier et le refus `credential_unavailable` en mode privé. Les lectures publiques restent possibles tant que le dépôt est public.

```powershell
.venv312\Scripts\python.exe scripts/mcp_token.py forget
Test-Path .gateway\mcp-github.secret
.venv312\Scripts\python.exe scripts/mcp_check.py --private
```

Un HTTP 401 indique un problème d’authentification. Un 403 peut signaler un refus de permission ou une limite. Un 404 peut correspondre à un objet absent ou inaccessible. En cas de 429, arrêter les essais et attendre la réinitialisation du quota. Le client ne réessaie pas automatiquement. [Dépannage de l’API REST](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api)
