# ADR 0006 — Collecte locale sans clé maître

Statut proposé pour l’[issue #11](https://github.com/farah-ben-harb/localvibecoding/issues/11). Voir les [preuves de validation](../phase8-validation.md).

## Contexte et options

Le poste Windows dispose de 24 Gio de RAM et d’une MX350 de 2 Gio. Le serveur MCP fonctionne par sessions courtes en stdio. L’endpoint natif LiteLLM demande une autorisation administrative. Une collecte directe imposerait de déléguer une clé à Prometheus. Windows Exporter fournirait des compteurs système supplémentaires, avec une installation distincte et un collecteur complémentaire pour MCP et NVIDIA.

## Décision

Utiliser un exporteur Python unique à la demande. Réutiliser psutil, les événements techniques existants et les compteurs numériques du callback LiteLLM. Interroger `nvidia-smi` à chaque collecte. Installer Prometheus et Grafana OSS depuis les distributions Windows sur D: et provisionner les trois tableaux de bord depuis Git.

## Conséquences

La clé maître reste réservée au proxy et à la sonde administrative. L’exporteur couvre les besoins matériels sans service Windows supplémentaire. Les compteurs de sessions courtes sont regroupés par outil. Les collectes interrompues peuvent perdre des événements et les séries anciennes expirent. La supervision ajoute une consommation mesurée de mémoire qui motive un démarrage à la demande.
