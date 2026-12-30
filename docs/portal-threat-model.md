# Modèle de menace du portail

Les actifs sont les sessions, les droits, les secrets émis une fois et les données de consommation. Le navigateur, le compte Windows, le stockage et l’API du gateway constituent des frontières distinctes.

| Menace | Contrôle du MVP | Risque résiduel |
|---|---|---|
| Vol de session ou requête intersite | Cookie HttpOnly, SameSite strict, origine contrôlée, jeton CSRF, expiration | HTTPS et cookie Secure requis pour le réseau |
| Accès à une autre identité | Rôle et propriétaire résolus côté serveur, alias générés, droits revérifiés | Le compte administrateur doit être protégé |
| Fuite de secret | Affichage unique, réponses sans cache, audit structuré, scripts par variables | Presse-papiers, extensions et processus du même compte |
| Contournement des limites | Compteurs par identité et réservation atomique, révocation préalable | Vérifier le comportement réel de LiteLLM avant activation |
| Réponse perdue ou doublon | Identifiant d’opération, état durable, blocage et réconciliation | Une interruption brutale peut nécessiter un contrôle hors ligne |
| Accès direct aux services | Boucle locale et séparation des données | Le poste partagé nécessite isolation réseau et comptes distincts |
| Fuite par les métriques | Agrégats autorisés, accès administrateur, absence de prompts | Les services de supervision exigent leurs propres contrôles |

Les données de démonstration sont fictives. Un acteur qui contrôle le compte Windows peut accéder aux fichiers locaux. Le déploiement institutionnel devra isoler les comptes de service et contrôler l’accès direct aux moteurs.

## Phase 11 bis — Canal HTTP privé

| Menace | Contrôle hors ligne | Vérification restante |
|---|---|---|
| Fuite de la clé maître ou d’un jeton | Authentification serveur, origine fixe, TLS, aucun corps brut remonté, stockage des références uniquement | Vérifier les journaux du proxy, la configuration TLS et le coffre de recette |
| Confusion de compte ou élévation de privilège | Identité stable, rôle restreint, relecture des droits, isolation des agrégats | Qualifier les rôles et restrictions réels sur les deux protocoles |
| Alias partagé ou réattribué | Correspondance exacte et contrôle du propriétaire avant suppression, puis relecture | Réserver les écritures au seul service de gestion |
| Doublon ou réponse perdue | Réservation persistante, index unique, blocage après incident et relecture | Confirmer la fin des écritures tardives avant récupération |
| Contournement du quota par rotation | Même identité, limites par utilisateur et par clé, révocation préalable | Cumul confirmé après rotation. [Compteurs perdus au redémarrage](portal-quota-ci.md). Qualifier la persistance et le refus en cas de panne. |
| Données partielles ou attribuées à autrui | Validation des entités, des totaux et de la pagination | Qualifier les agrégats bêta et leur délai de consolidation |
| Exposition de l’administration | Liste des sept routes du client et séparation des origines | Tester les refus Nginx et l’isolation réseau avant ouverture |

L’[ADR 0010](adr/0010-portal-litellm-integration.md) décrit les frontières. Le [rapport hors ligne](portal-integration-validation.md) et la [recette administrative isolée](portal-admin-recipe-report.md) documentent les contrôles exécutés et les limites restantes.
