# Qualification continue du portail

Les workflows sont exécutés sur des runners GitHub hébergés, sans secret
institutionnel. Le contrôle général vérifie les branches de fonctionnalité
et les PR vers main. Les trois recettes spécialisées se déclenchent sur
modification du code concerné sur les branches autorisées et sur main.
Une revue qui porte uniquement sur la documentation peut s'appuyer sur
la dernière révision fonctionnelle, en vérifiant le diff.

| Contrôle | Exécution | Preuve |
| --- | --- | --- |
| [Lab CI](../.github/workflows/ci.yml) | Python Windows et Ubuntu, portail, contrats HTTP, OIDC, Ruff, Bandit, Gitleaks, actionlint, promtool et pip-audit | JUnit et rapports de dépendances |
| [HTTPS](../.github/workflows/portal-edge.yml) | Nginx et TLS, RBAC, sessions, refus d'accès, rotation, révocation, SSE et métriques | Codes et compteurs, accès depuis un UID étudiant |
| [Quotas](../.github/workflows/portal-quotas.yml) | Deux workers LiteLLM, débit par identité, refus, parallélisme, persistance, statistiques et panne Redis | Compteurs, appels au fournisseur et agrégats |
| [Restauration](../.github/workflows/portal-recovery.yml) | Vérification du profil, OIDC, unités systemd, reprise sur PostgreSQL, Redis et SQLite | Résultats de restauration et refus de reprise incorrecte |

## Limites d'exécution

Les actions sont épinglées. Les jobs disposent de contents read, sans
persistance du jeton de checkout. Aucune exécution privilégiée à partir
d'une PR externe. Les dépendances sont préparées avant l'isolement réseau.
La qualification se déroule ensuite dans un espace réseau et PID dédié,
avec boucle locale seule, environnement reconstruit, utilisateur sans
capacités, identités fictives et ressources temporaires. La surveillance
interrompt les essais sous 4 Gio disponibles. Le fournisseur déterministe
ne charge aucun modèle. Les contrôles OIDC emploient une autorité en mémoire.

Le lanceur vérifie le nettoyage, la révocation des clés de test et
l'absence de secrets dans les données publiées. Les rapports Markdown et
JSON désignent le commit et l'exécution. Ils excluent les données de
sauvegarde, les certificats privés et les corps de réponse. Les artefacts
sont conservés sept jours. Les résultats importants et les limites sont
consignés durablement dans les rapports versionnés.

## Historique de qualification

Le [premier passage HTTPS](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53132242278)
a reçu HTTP 200 pour la création de clé. Le nouveau canal administratif
ne renseignait pas l'observateur de recette. La comparaison de la clé
a donc échoué. Les clés ont été révoquées et tous les ports libérés.
La correction conserve l'observation en mémoire dans le banc de test.

La [restauration](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53132242202)
a vérifié une ligne PostgreSQL, le mode SQLite, trois entrées Redis dont
un compteur à 5 et le refus d'une reprise avec un nombre incorrect.
Quatre tests OIDC, quatre tests de profil, deux tests de métriques et
dix-huit contrôles de recette sont passés. Les unités ont été vérifiées
par systemd-analyze, sans activation.

Le [nouveau passage HTTPS](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53132557196)
a confirmé les deux générations, les deux refus 429 et le refus 503
pendant la panne Redis. L'observateur a vérifié la mesure du premier
événement SSE et les compteurs d'erreurs. Le contrôle final indique
zéro clé résiduelle et zéro port ouvert.

La [qualification des quotas](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53132242215)
a vérifié le redémarrage des deux workers, la panne Redis et la reprise.
Les treize générations admises ont été rapprochées des agrégats. Les
requêtes refusées n'ont déclenché aucune génération. La [CI générale](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53132623837)
a réussi sur la version documentée.

## Revue

Contrôler le SHA, la conclusion et les preuves de chaque recette. Une
annulation par concurrence impose de retrouver la dernière exécution de
la branche. En cas d'échec, conserver le lien et le constat, corriger la
cause et rejouer sur une nouvelle révision. Si une fuite est suspectée,
suspendre la publication et appliquer la procédure de sécurité.

Le [résultat OpenCode](portal-e2e-ubuntu.md) reste expérimental. Les
tests déterministes valident les contrats de plateforme. Les agents
réels sont qualifiés séparément et restent hors des déclenchements
automatiques sur les branches de préparation institutionnelle.
