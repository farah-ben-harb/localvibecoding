# ADR 0015 — Entrée HTTPS et isolation du portail

Statut proposé · [Issue #31](https://github.com/farah-ben-harb/localvibecoding/issues/31) · [Recette HTTPS](../portal-https.md)

## Décision

Nginx termine TLS sur une adresse explicite et un port 443 unique. Deux noms DNS séparent les cookies du portail et le jeton des agents. Les routes et méthodes sont contrôlées sur la cible brute de la requête avant tout transfert. L’application continue à valider l’identité, les droits et les paramètres. L’hôte agents ne connaît que les deux opérations textuelles et la liste des modèles. La clé maître reste dans le worker et le service administratif privé. Le worker exige un canal de confiance et la coordination Redis de l’ADR 0013.

## Options examinées

Un hôte unique partagerait l’origine des sessions et des clients. Un routage générique vers LiteLLM exposerait sa surface administrative. Deux hôtes avec une liste restrictive limitent l’accès au contrat de chaque client. Les connexions SSE transmettent les événements en continu. La répétition automatique d’une requête de génération pourrait débiter deux fois une identité.

## Conséquences

La configuration publique des assistants vient d’un couple de noms administrés. Le navigateur ne choisit pas la destination. Le canal FastAPI est vérifié par TLS, le relais agents reste sur la boucle locale. Il faut segmenter aussi les processus locaux, contrôler les accès entrants et minimiser les sorties. La recette vérifie une politique locale par UID. La zone DNS, le certificat institutionnel et les règles réseau de l’école restent à approuver.

## État du candidat v1.1.0-rc.1

Entrée HTTPS qualifiée dans le réseau de test. L’adresse et la chaîne TLS institutionnelles restent à valider. [PR #37](https://github.com/farah-ben-harb/localvibecoding/pull/37) · [Preuves et limites](../portal-https.md) · [Rapport de synthèse](../esigelec-final-report.md).
