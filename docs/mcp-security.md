# Sécurité des outils MCP

## Frontières de confiance

Le serveur n’expose que les sept outils déclarés. Le lanceur sélectionne un seul outil avec `--tool`. La même restriction s’applique à la découverte et aux appels. Le serveur rejette les noms inconnus et les paramètres supplémentaires. Il ne propose aucun shell, chemin libre, téléchargement, écriture distante ou gestion de clés.

Les données GitHub sont non fiables. Les titres, descriptions, corps, commentaires, noms d’utilisateurs, liens et messages d’erreur sont exclus des réponses. Le serveur conserve uniquement des compteurs bornés, des booléens, des états énumérés et des dates au format contrôlé. Les fixtures vérifient que des instructions injectées dans les champs libres ne parviennent ni au modèle ni au journal.

Le [catalogue](../mcp_servers/project.py) autorise exactement `overview.md` et `operations.md` sous `docs/mcp/`. Le serveur refuse les autres noms, les chemins absolus, les traversées, les flux NTFS alternatifs, les liens symboliques, les points de réanalyse et les fichiers à liens multiples. Il vérifie l’empreinte du contenu lu. Toute modification exige une revue humaine avant mise à jour de l’empreinte. Une empreinte valide ne garantit pas la qualité du texte approuvé.

## Limites d’exécution

| Contrôle | Limite |
|---|---|
| Appels MCP | 30 par minute glissante et par processus |
| Requêtes GitHub | 6 par minute glissante et par processus |
| Réponse REST | 512 Kio, sans compression |
| Fiche locale | 2 048 octets |
| Résultat structuré | 3 072 octets de JSON UTF-8 avant encapsulation MCP |
| Délai réseau | 8 s par requête GitHub |
| Délai agent | 90 s, deux tours configurés |
| RAM | 2 048 Mio disponibles au départ, arrêt sous 1 536 Mio |

Le serveur sérialise les appels. Les limites locales sont réinitialisées au redémarrage du processus. Les contrôles d’arguments et de dépôt précèdent le débit REST. Les agents utilisent des clés virtuelles temporaires limitées à `local-qwen-1.7b`, 8 RPM, 8 192 TPM et une requête simultanée. Le lanceur vérifie la révocation. La clé maître reste dans le processus d’administration.

## Réseau et isolation Windows

Le profil du client bloque les fournisseurs cloud et la découverte directe d’Ollama. Les anciennes règles réseau restent actives par défaut. Pour une tâche GitHub publique, le surveillant accepte uniquement les connexions au port 443 vers les adresses résolues pour `api.github.com` par le processus Python correspondant à la commande MCP attendue. Le serveur vérifie TLS et utilise une URL fixe. Les connexions directes des agents à Ollama et à PostgreSQL restent interdites.

Les Jobs Windows limitent la durée de vie des processus. Les agents et le serveur partagent le compte Windows et peuvent hériter d’éléments d’environnement. Le serveur retire les variables de clés connues dès son démarrage. DPAPI protège la copie au repos sous le compte courant. Un processus compromis du même compte pourrait accéder aux fichiers ou à la mémoire. L’échantillonnage TCP peut manquer des connexions brèves et une adresse IP seule ne prouve pas l’identité du service. Le contrôle des chemins ne garantit pas l’absence de course avec un processus local hostile.

Le journal `.gateway/mcp-events.jsonl` contient uniquement l’heure, l’outil reconnu, le statut, le refus, la durée et les compteurs HTTP. Le banc écrit ses mesures dans `.gateway/phase7-results.jsonl`. Les profils des clients sous `.gateway/phase7/` peuvent conserver des échanges de test. Utiliser uniquement des tâches fictives et des métadonnées autorisées. Les journaux, profils et secrets restent hors Git. Voir la [révocation GitHub](mcp-github-integration.md#révocation).
