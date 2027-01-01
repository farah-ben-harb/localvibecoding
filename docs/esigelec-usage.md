# Guide étudiant et administrateur

Ces instructions concernent le profil connecté après ouverture par l'école.
Pour une démonstration autonome, suivre [le guide du simulateur](portal-guide.md).
Les noms institutionnels sont communiqués par le service informatique.

## Étudiant

1. Ouvrir le nom HTTPS du portail fourni par l'école. Vérifier le certificat et utiliser la connexion institutionnelle. En cas de compte non associé, contacter l'administrateur.
2. Consulter le catalogue, les modèles autorisés, la consommation et les quotas. Les données indisponibles restent signalées. Les statistiques d'activité couvrent les sept derniers jours UTC.
3. Créer une clé dans la rubrique des clés. La durée maximale du profil connecté est de 15 minutes. Copier le secret une seule fois dans le terminal privé. Garder l'alias pour la gestion. Éviter les captures, la synchronisation du presse-papiers et les fichiers de projet.
4. Dans l'assistant, choisir Claude Code CLI, le modèle et le système. Utiliser un répertoire vide et un terminal dédié. Vérifier que l'origine proposée correspond au nom HTTPS des agents. Utiliser l'invite masquée pour le secret. Respecter les consignes MCP en lecture seule.
5. Commencer par une question courte sur un exercice autorisé. Vérifier la réponse et les appels d'outils. Pour OpenCode, utiliser le profil expérimental uniquement sur autorisation. La même clé peut servir aux deux clients. Les quotas restent communs.
6. En cas de 429, attendre la fenêtre suivante. En cas de 401, vérifier l'expiration et l'alias. En cas de 403, vérifier les droits. En cas de 503, interrompre les demandes et signaler l'indisponibilité.
7. Si la clé est perdue ou compromise, révoquer puis vérifier l'invalidation. Renouveler uniquement après confirmation. Si le résultat est incertain, contacter l'administrateur avec l'alias et l'heure, sans communiquer le secret.
8. En fin de séance, révoquer la clé, exécuter le nettoyage de l'assistant, fermer le terminal et se déconnecter. La déconnexion du navigateur seule laisse la clé valide jusqu'à révocation ou expiration.

## Administrateur

1. Utiliser le réseau de gestion et l'identité administrative approuvée. Contrôler les sondes, le mode du portail, les certificats et l'état de coordination.
2. Créer le compte étudiant avec un identifiant unique. Utiliser une valeur aléatoire privée pour le champ local. Associer le sujet OIDC par la procédure d'exploitation, puis vérifier la connexion. Le profil OIDC désactive la connexion par mot de passe.
3. Attribuer le modèle, le plafond de requêtes et de tokens par minute. Synchroniser les droits et contrôler le résultat. Les changements de droits peuvent invalider les sessions. Les clés ont une limite d'une requête simultanée.
4. Avant toute réduction de droits, révoquer la clé et vérifier son absence. Contrôler l'audit et la consommation cumulée après rotation. Les quotas restent attachés à l'identité.
5. En cas d'opération incertaine, vérifier l'alias, le propriétaire et l'état distant via le canal privé. Utiliser la réconciliation. En cas de révocation confirmée suivie d'un échec de création, vérifier l'absence de clé avant une nouvelle émission.
6. Pour un départ, utiliser la désactivation, vérifier l'invalidation des sessions et des clés, puis tester le refus. Si la révocation échoue, garder le compte désactivé et suspendre les admissions concernées.
7. En cas d'incident, conserver les codes, durées et identifiants d'opération nécessaires. Suivre la [procédure de reprise](ubuntu-deployment.md) et la [politique de sécurité](../security/SECURITY.md).
