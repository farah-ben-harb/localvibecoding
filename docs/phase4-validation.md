# Validation de la phase 4

Essais du 24 décembre 2026 sur Windows 11, Python 3.10.3, Node 24.18.0, PostgreSQL 17.12 et LiteLLM 1.115.0. Le volume D: disposait de 114 Gio libres et la RAM disponible initiale atteignait environ 6,1 Gio. Le 4B a laissé environ 2,46 Gio libres lors du contrôle. Les mesures dépendent de la charge du poste.

## Contrôles

| Vérification | Résultat |
|---|---|
| Binaires EDB | SHA-256 conforme à l’empreinte officielle |
| PostgreSQL | 127.0.0.1:5432, SCRAM, compte applicatif limité |
| Migrations Prisma | 286 terminées, aucune en attente |
| Proxy et Ollama | 127.0.0.1:4000 et 127.0.0.1:11434 |
| Santé et modèles | HTTP 200 |
| Liste et chat sans clé ou avec clé invalide | HTTP 401 |
| Création des clés et chat autorisé des deux profils | HTTP 200 |
| Accès au second alias depuis chaque profil | HTTP 403 |
| Administration avec clé virtuelle | HTTP 401 |
| Streaming 1.7B | HTTP 200, fragment visible et marqueur DONE |
| Quota RPM | 1 appel accepté, deuxième refusé avec HTTP 429 sur une clé temporaire à 1 RPM |
| Quota TPM | HTTP 429 dès le premier appel avec 1 TPM et 10 RPM |
| Révocation | HTTP 200, puis HTTP 401 avec la clé révoquée |
| Rotation OpenCode | Remplacement réussi, ancienne clé 401 et nouvelle clé 200 |
| Redémarrage PostgreSQL puis LiteLLM | Deux profils reconnus et compteurs conservés |
| Sauvegarde | Catalogue de l’archive vérifié. Restauration refusée sur la base peuplée |
| Tests unitaires et dépendances | 12 tests réussis, 153 paquets compatibles |

Le test TPM valide un refus à seuil très bas. Il reste à mesurer la fenêtre complète aux quotas des profils réels. Les réponses aux tests HTTP ont été obtenues avec le client de vérification. Les logiciels agents restent hors de cette campagne.

## Consommation observée

| Profil | Appels | Tokens |
|---|---:|---:|
| OpenCode avant rotation | 2 | 52 |
| OpenCode après rotation | 1 | 26 |
| Claude Code | 1 | 34 |

Les autres lignes proviennent des vérifications et des clés temporaires. Sur les 12 lignes inspectées, aucun des six secrets actifs ni le contenu de la requête de test n’a été retrouvé. Le contrôle a également couvert les fichiers suivis, le diff et le journal PostgreSQL. Les ACL des six fichiers DPAPI et du cluster autorisent le compte courant, SYSTEM et les administrateurs.

## Limites et reprise

Le démarrage a nécessité la désactivation du watchdog Prisma sous Windows. Les contrôles de connexion au démarrage restent actifs. La rotation native de LiteLLM a renvoyé HTTP 500. Le remplacement suivi de la révocation a fonctionné. Une restauration complète sur un cluster vierge reste à tester. L’authentification protège le proxy, tandis que les processus du même compte peuvent joindre directement Ollama.

Reproduire les contrôles avec `Test-LiteLLM.ps1 --full`, `scripts/iam.py validate` et `scripts/postgresql.py check` dans le venv du projet. Voir les [procédures PostgreSQL](postgresql-integration.md) et [IAM](iam-and-virtual-keys.md).
