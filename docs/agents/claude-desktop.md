# Claude Desktop avec Qwen3 local

Qualification du 30 décembre 2026 sur la révision `66fc7f4`. Claude Desktop 20.10192.1, Windows 11, Intel i7-1165G7, 24 Gio de RAM, NVIDIA MX350 de 2 Gio, LiteLLM 1.115.0 et Ollama. Le modèle chargé était `qwen3:1.7b` avec 4 096 tokens de contexte. Les mesures proviennent d’une session interactive distincte des campagnes de phase 6.

**Chat texte validé. Code partiellement validé.** La boucle MCP en lecture seule a abouti dans Desktop. Deux essais de lecture de fichier ont échoué. Le [choix des clients](../adr/0011-desktop-profiles.md) conserve Claude Code CLI pour le travail agentique et OpenCode comme alternative.

## Routage et état final

Les ports ci-dessous sont sur `127.0.0.1`. Les adaptateurs expérimentaux sont des composants locaux hors Git. Une installation standard du dépôt fournit la passerelle et le serveur MCP. Elle ne crée pas les profils Desktop.

| Port | Composant | État après qualification |
|---|---|---|
| 4001 | Adaptateur du profil `LocalVibeCoding`, chat texte | Profil actif, liste des modèles vérifiée par HTTP 200 |
| 4002 | Adaptateur du profil `LocalVibeCoding-Code`, qualification des outils | Profil conservé et inactif, écoute arrêtée, clé révoquée |
| 4000 | LiteLLM, authentification, quotas et filtrage | Passerelle commune aux agents et aux adaptateurs |
| 11434 | Ollama | Moteur local, chargement à la demande |
| 5432 | PostgreSQL | Comptabilité et identités de LiteLLM |
| Aucun | Serveur MCP Python | Processus stdio lancé par le client dans la session Code |

Desktop vérifie les identifiants de modèles dans sa configuration de passerelle. Chaque adaptateur présentait une seule route de compatibilité `claude-haiku-4-5` sous un libellé explicite Qwen3. Cette route locale était traduite en `local-qwen-1.7b`. LiteLLM a enregistré `ollama_chat/qwen3:1.7b` pour toutes les requêtes Code. Le profil ne proposait aucun fournisseur de repli. La fenêtre de contexte annoncée par le sélecteur Desktop peut différer du contexte alloué par Ollama. Utiliser la valeur observée sur le moteur pour dimensionner les requêtes. [Configuration Desktop](https://claude.com/docs/third-party/claude-desktop/gateway#models)

## Contrat des adaptateurs

Chaque profil utilise un assistant d’authentification local qui lit une clé virtuelle protégée par DPAPI et la remet à Desktop par un canal privé. Les clés des deux profils sont distinctes et limitées au 1.7B. Le test Code a utilisé une validité de 30 minutes, 8 requêtes et 8 192 tokens par minute, avec une seule requête simultanée. Une clé expirée a été renouvelée pendant la campagne. La clé maître reste réservée au provisionnement.

Les adaptateurs contrôlent l’hôte, la provenance, la clé et le modèle. Ils acceptent `GET /v1/models` et `POST /v1/messages`. Le filtre de la passerelle conserve son plafond de 64 Kio et sa validation des blocs, des outils et des arguments. Le plafond de génération est de 256 tokens au proxy. La route Code limite la sortie à 128 tokens par requête.

| Traitement | Chat 4001 | Code 4002 |
|---|---|---|
| Entrée | Texte seul. Les pièces jointes et les résultats d’outils sont refusés. | Texte, appels et résultats d’outils autorisés dans le scénario. |
| Instructions | Consigne locale courte, suppression des rappels internes et des doublons consécutifs. | Consigne courte et schéma de l’outil requis. Les définitions non retenues sont comptées. |
| Contexte | Conservation des échanges récents dans un budget conservateur en octets. | Vérification du budget avant transmission. Refus des requêtes trop longues. |
| Outils | Aucune définition transmise au moteur. | Un seul outil par essai. Validation du nom, des arguments et de la correspondance entre appel et résultat. |
| Flux | Transmission des événements SSE. | Mise en tampon de la réponse bornée pour valider l’appel avant remise à Desktop. |

Les deux adaptateurs lisent les champs JSON et les définitions d’outils progressivement, avec un tampon de 256 Kio. Les tailles en octets servent de garde-fou. Les compteurs de tokens proviennent de LiteLLM. Le démarrage exige 3 Gio libres. La route Code vérifie ce seuil avant chaque inférence et interrompt le flux sous 2 Gio. La route Chat contrôle les 2 Gio avant envoi.

## Chat et gestion des erreurs

Dans une conversation neuve, la question de 46 octets a produit une requête de 284 613 octets. Elle incluait 143 600 octets d’instructions système et 99 523 octets pour 52 outils. La première version de l’adaptateur accumulait tout le corps et renvoyait HTTP 413 avant LiteLLM. Le message générique de Desktop mentionnait 32 Mo. Après lecture progressive et réduction du contexte, le port 4000 a reçu 401 octets et renvoyé HTTP 200. La réponse affichée a consommé 95 tokens d’entrée et 44 de sortie.

| Signal | Interprétation et vérification |
|---|---|
| 401 | Contrôler l’expiration et l’identité du profil. La clé Chat a été refusée sur 4002. |
| 403 | Vérifier le modèle et le périmètre de l’action. Une requête auxiliaire du second essai de lecture a été refusée sur 4002 avant le proxy. |
| 404 | Une route auxiliaire absente peut coexister avec une inférence réussie. Vérifier la méthode et le statut de `POST /v1/messages`. |
| 413 | Comparer les tailles reçues et transmises. Si aucun octet n’est transmis, examiner le tampon ou le budget local. |
| 400 avec pièce jointe | Le port 4001 refuse les blocs image ou document, y compris dans l’historique. Deux essais fictifs ont confirmé le refus explicite et zéro octet envoyé. Le filtre 4000 refuse aussi ces formats. |

Ollama annonce `completion`, `tools` et `thinking` pour le 1.7B, sans capacité visuelle. Pour une capture, utiliser l’OCR local et coller le texte dans une nouvelle conversation. L’interprétation du contenu visuel nécessiterait un modèle et une route distincts.

## Code et MCP en lecture seule

Le dossier fictif contenait une configuration de projet `.mcp.json` pour le serveur `lab`, lancé en stdio avec `--tool get_project_summary`. Le mode Manuel exigeait une confirmation ponctuelle. Le profil limitait les fichiers au dossier d’essai, interdisait les commandes shell et bloquait le mode de contournement des permissions. Les outils GitHub étaient hors périmètre.

1. Desktop a affiché un connecteur avec un outil. Les premières requêtes proposaient 124 définitions, sans le schéma attendu dans les données reçues par l’adaptateur.
2. Sur demande explicite du résumé, l’adaptateur a vérifié la configuration du serveur et fourni le schéma local épinglé de `mcp__lab__get_project_summary`. Seul cet outil était présenté à Qwen.
3. Qwen a émis un bloc `tool_use` avec arguments vides. Desktop a demandé une autorisation, accordée pour cet appel seulement.
4. Le serveur a enregistré `get_project_summary` avec le statut `ok`, 2,057 ms et zéro requête GitHub. Desktop a transmis le `tool_result` associé à l’identifiant d’appel.
5. Le modèle a reçu le résultat et a restitué la révision `99a75b76`, vérifiée contre la valeur de `mcp_servers.project.summary().revision`. Cette révision identifie le document approuvé. Le second envoi du résultat correspond à une nouvelle inférence, sans deuxième exécution MCP.

| Essai | HTTP adaptateur / LiteLLM | Entrée / sortie | Vérification |
|---|---|---:|---|
| Code, texte court | 200 / 200 | 75 / 2 | Réponse attendue dans Desktop |
| Sonde directe, appel puis réinjection | 200 / 200 à chaque tour | 167 / 22 puis 148 / 9 | Révision exacte, hors interface |
| Desktop, génération de l’appel | 200 / 200 | 167 / 22 | `tool_use` et demande d’autorisation |
| Desktop, retour puis réponse finale | 200 / 200 à chaque tour | 215 / 15 puis 576 / 4 | Résultat réinjecté et révision exacte |
| Desktop, lecture de `sample.txt`, deux essais | 200 / 200 à chaque essai | 171 / 18 puis 175 / 18 | Texte JSON sans bloc `tool_use` ni valeur de contrôle |

Le bilan des clés Code comprend 22 requêtes LiteLLM, 6 277 tokens d’entrée et 360 de sortie. Il inclut les titres automatiques, les essais directs et les reprises. Les sondes de découverte sans inférence sont exclues. Une première réinjection a été suspendue sous 3 Gio libres, puis reprise lors d’une nouvelle sonde.

Les deux échecs de lecture ont arrêté la progression avant création, modification et exécution de tests par l’agent. Le test Python de référence a réussi séparément. La qualification ne couvre ni l’écriture ni l’exécution de code depuis Desktop. La [validation MCP des clients CLI](../phase7-validation.md) couvre un périmètre différent.

## Contrôle sans inférence

Dans Desktop, vérifier le profil actif sous **Développeur → Configurer l’inférence tierce**, puis le libellé Qwen3 dans l’onglet **Claude**. Depuis PowerShell, vérifier les écoutes et la disponibilité de LiteLLM.

```powershell
Get-NetTCPConnection -State Listen | Where-Object LocalPort -in 4000,4001,4002,11434 |
    Select-Object LocalAddress,LocalPort
(Invoke-WebRequest http://127.0.0.1:4000/health/liveliness -NoProxy -TimeoutSec 5).StatusCode
```

Attendre les ports 4000, 4001 et 11434 sur la boucle locale et aucune écoute sur 4002. La santé du proxy ne garantit pas la validité de la clé. Pour vérifier l’accès, utiliser la découverte des modèles avec l’assistant d’authentification du profil. Le bouton de test d’inférence consomme des tokens. Ne pas l’utiliser pour ce contrôle.

Pour une nouvelle qualification, réserver un créneau, provisionner une clé temporaire distincte, vérifier le dossier fictif et limiter le serveur au seul outil demandé. À la fin, réactiver Chat, révoquer la clé Code, vérifier le refus de l’ancienne clé et arrêter uniquement l’adaptateur de test. Conserver les statuts, tailles, compteurs et verdicts expurgés.
