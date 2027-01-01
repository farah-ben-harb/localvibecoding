# Cahier de recette et matrice de traçabilité

Remplir une fiche par exécution. Indiquer l'environnement, le SHA, les versions,
le profil et les empreintes des dépendances, la date UTC et le responsable.
Conserver uniquement les données expurgées. Chaque ligne doit préciser le résultat
observé, la preuve et l'une des décisions **réussi**, **échoué**, **bloqué**
ou **à exécuter**. Une réussite de laboratoire ne vaut que pour la configuration
testée. Tous les contrôles institutionnels restent à exécuter.

| Exigence | Contrôle reproductible | Preuve disponible | Validation sur site |
| --- | --- | --- | --- |
| Portail connecté | [Contrats HTTP](../portal/tests/test_litellm.py) et [intégration](../portal/tests/test_integration.py) | [Recette administrative](portal-admin-recipe-report.md) | Vérifier les migrations et le mode connecté. |
| Identité et droits | [OIDC](../portal/tests/test_oidc.py), signature, audience, issuer, expiration, code, PKCE, rejeu | [Fournisseur fictif](portal-oidc.md) | Vérifier l'émetteur, les deux rôles et les sujets approuvés. |
| Sessions, RBAC et CSRF | [Scénario HTTPS](../scripts/portal_recipe/edge.py) | [Recette HTTPS](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53132557196) | Rejouer depuis un poste hors réseau de gestion. |
| Secrets et accès | [Sonde étudiante](../scripts/portal_recipe/student.py) et [filtre](../config/nginx/portal.conf) | [TLS et isolation](portal-https.md) | Confirmer les deux DNS, les refus et les flux sortants. |
| Clé unique, rotation et révocation | [Tests de concurrence et d'incertitude](../portal/tests/test_integration.py) | [Rapport Ubuntu](portal-e2e-ubuntu.md) | Vérifier les refus après rotation, expiration et départ. |
| Quotas et consommation | [Scénario à deux workers](../scripts/portal_recipe/quotas.py) | [Redis et quotas](portal-redis-validation.md) | Vérifier l'isolation du profil cible et la consommation cumulée. |
| Agents et outils | [Résultats réels](portal-e2e-ubuntu.md) | Claude Code qualifié, OpenCode expérimental | Rejouer sur le modèle choisi, vérifier l'outil MCP. |
| Supervision | [Tests de métriques](../tests/test_portal_metrics.py) et [alertes](../monitoring/portal/alerts.test.yml) | [Règles et tableau](portal-observability.md) | Vérifier GPU, vLLM, réception des alertes et rétention. |
| Sauvegarde et reprise | [Scénario de restauration](../scripts/portal_recipe/recovery.py) | [Stockages fictifs et unités](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53132557161) | Vérifier la copie chiffrée, les propriétaires et le retour arrière. |
| Installation | [Tests de profil](../tests/test_ubuntu.py) | [Guide Ubuntu](ubuntu-deployment.md) | Vérifier les dépendances, les services et le modèle local. |
| CI et sécurité | [Workflows](portal-devsecops.md) | [Lab CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53132623837) | Vérifier le SHA retenu et les résultats des contrôles. |
| Capacité | [Campagne par paliers](esigelec-load.md) | Protocole préparé | Mesurer sur les GPU réservés. |

## Séquence sur site

Préparer deux étudiants A et B et un administrateur fictifs, un modèle
local approuvé, des quotas bornés et une copie de restauration. Vérifier
l'environnement avec le [diagnostic](ubuntu-deployment.md). Aucune
panne provoquée sur une infrastructure occupée.

| Test | Action | Critère d'acceptation |
| --- | --- | --- |
| R01 | Contrôler TLS sur les deux noms et la chaîne avec la CA approuvée. Vérifier les accès étudiants aux ports privés. | Seul 443 est accessible. Refus du certificat inconnu, du mauvais nom et des chemins administratifs côté agents. |
| R02 | Connecter A, B et l'administrateur. Tester un compte non lié, un retour rejoué, une requête sans CSRF et la déconnexion. | Identités et rôles corrects. Rejeu et accès indu refusés. Session fermée. |
| R03 | Attribuer et synchroniser le modèle. Créer une clé pour A et tenter une émission concurrente. | Une seule clé active, affichage unique, aucune donnée sensible dans l'audit. |
| R04 | Demander la rotation de A avec la session de B. Désactiver B avec une clé active. | HTTP 403 pour l'accès croisé. Sessions et clé de B invalidées. |
| R05 | Exécuter un prompt court, une génération de code et un appel MCP en lecture seule. | Réponse attendue, tests fonctionnels réussis, outil approuvé exécuté. Flux reçu avant fin de production. |
| R06 | Dépasser les limites RPM puis TPM séparément. Tester une requête simultanée et un modèle non autorisé. | Refus 429 pour le quota, refus du modèle, aucun appel moteur supplémentaire. |
| R07 | Renouveler A dans la même fenêtre. Réessayer l'ancienne clé et la nouvelle. | Ancienne clé refusée. Quota maintenu jusqu'à la fin de fenêtre. Retour à 200 après expiration du plafond. |
| R08 | Sur la copie isolée uniquement, arrêter Redis et redémarrer les workers. Vérifier la reprise et le refus d'une restauration incomplète. | HTTP 503 tant que la coordination est perdue. Reprise contrôlée, compteurs cohérents, aucune transmission au moteur lors des refus. |
| R09 | Comparer les requêtes et tokens de chaque étudiant aux agrégats LiteLLM, attendre la consolidation et vérifier les alertes. | Aucun mélange entre comptes. Réconciliation des données disponibles et absence de valeurs inventées. |
| R10 | Tester l'expiration, révoquer les clés et vérifier le refus. Restaurer les données fictives dans une cible vide. | Aucun accès résiduel. Sauvegarde contrôlée, reprise vérifiée et accès fermés en cas de divergence. |
| R11 | Mesurer les paliers autorisés et fermer les profils. | Rapport par palier, aucune clé temporaire active et décision de capacité signée. |

Le [résultat de la phase 11](portal-e2e-ubuntu.md) conserve les échecs
OpenCode. Pour cet agent, répéter les contrôles de contenu à profil identique
et consigner les divergences. Une réponse HTTP 200 ne valide pas à elle seule
l'exercice demandé.
