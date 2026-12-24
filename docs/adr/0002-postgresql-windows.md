# ADR 0002 — PostgreSQL natif sous Windows

Statut proposé pour validation dans l’[issue #3](https://github.com/farah-ben-harb/localvibecoding/issues/3).

## Contexte et options

Le laboratoire doit conserver les identités et la consommation de LiteLLM entre deux démarrages. La virtualisation est indisponible. Le poste dispose de 24 Gio de RAM, 2 Gio de VRAM et de 114 Gio libres sur D: lors du contrôle.

Un service Windows installé par l’assistant EDB facilite le démarrage automatique mais implique une installation système. Un conteneur exige un moteur disponible. Un cluster PostgreSQL utilisateur permet de conserver la base sur D: et de démarrer uniquement pendant les essais.

## Décision

Utiliser l’archive Windows x64 officielle EDB de PostgreSQL 17.12, vérifiée par SHA-256. Exécuter le cluster à la demande sur la boucle locale avec SCRAM, un compte applicatif dédié et des secrets DPAPI. Utiliser les migrations LiteLLM via Prisma et conserver les deux alias existants.

## Conséquences

Le choix évite une intervention administrateur. Les scripts doivent gérer le démarrage, les sauvegardes et les mises à jour. La base et le proxy partagent la RAM avec Ollama. Le contrôle de démarrage remplace la surveillance du processus Prisma incompatible avec Windows. Les données restent dépendantes du disque local et du profil Windows.

Voir le [guide opérationnel](../postgresql-integration.md) et les [résultats](../phase4-validation.md).
