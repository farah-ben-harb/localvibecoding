# ADR 0014 — Profil local du portail connecté

Statut proposé pour l’exploitation locale · [Issue #23](https://github.com/farah-ben-harb/localvibecoding/issues/23) · [Preuves et limites](../portal-e2e-validation.md)

## Contexte

La [qualification Redis](0013-portal-redis-coordination.md) a montré que la persistance des quotas exige à la fois le limiteur LiteLLM et un contrôle de disponibilité avant admission. Une configuration limitée au lanceur de recette serait facile à omettre lors du déploiement.

## Décision

Le [profil YAML](../../config/portal-litellm.yaml) définit la coordination TLS native, le refus sur panne et une seule destination Ollama sur la boucle locale. Le [module d’exploitation](../../scripts/portal_runtime.py) vérifie la configuration, le marqueur de l’instance et le `run_id` Redis. Un démarrage sans coordination valide échoue. Une perte de coordination pendant l’exploitation bloque les nouvelles générations en HTTP 503. Le worker retire le titre de canal avant transmission à LiteLLM.

Le worker et l’entrée des agents ont des points d’entrée séparés. Seul le worker reçoit la clé maître. L’entrée accepte la liste des modèles et les deux routes textuelles. Elle reconstruit les requêtes vers une origine fixe et transmet le flux de réponse. Le canal administratif privé conserve sa propre authentification. La qualification Ubuntu remplace seulement les modèles et le délai d’appel par les paramètres de la fixture. Le contrôle Redis est commun.

## Conséquences et limites

Un lancement direct de LiteLLM avec le YAML seul perdrait la sonde d’admission. Le déploiement doit donc passer par le module protégé. L’alternative d’un compteur en mémoire perd les consommations au redémarrage. La consultation des agrégats PostgreSQL introduit un délai incompatible avec une admission concurrente.

Le profil est limité à la boucle locale. La procédure de reprise de l’ADR 0013 s’applique avant toute réactivation. Le provisionnement de Redis, du canal administratif, du stockage durable et de l’isolation réseau reste une responsabilité d’exploitation. La vérification du profil, le test des pannes Redis et la recette réelle des agents ont des preuves distinctes. La qualification du fournisseur Ollama et du transport des flux reste ouverte.

## Qualification du profil sur Ubuntu

Le [rapport de phase 11 quater](../portal-e2e-ubuntu.md) décrit les mesures du runner CPU avec le modèle réel et les deux clients. La recette vérifie le transport des flux, la consommation cumulée et l’isolement réseau avec un seul worker. La qualification de la coordination entre workers conserve son propre fournisseur déterministe. L’ouverture partagée reste une décision distincte.

## État du candidat v1.1.0-rc.1

La recette Ubuntu CPU a qualifié le parcours Claude Code. Les deux contrôles de contenu OpenCode ont échoué au dernier passage. [PR #24](https://github.com/farah-ben-harb/localvibecoding/pull/24) · [Preuves et limites](../portal-e2e-ubuntu.md) · [Rapport de synthèse](../esigelec-final-report.md).
