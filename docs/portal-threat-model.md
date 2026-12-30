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
