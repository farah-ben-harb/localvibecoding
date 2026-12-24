# Inventaire matériel et logiciel

Inventaire réalisé pendant la phase 1, sur le PC local Windows. Les valeurs sont des observations de la machine, pas des résultats de benchmark.

## Matériel

| Élément | Observation |
|---|---|
| Fabricant / modèle | Dell Vostro 15 3510 |
| Système | Windows 11 Professionnel 64 bits, build 26300 |
| CPU | Intel Core i7-1165G7, 4 cœurs / 8 threads, fréquence maximale observée 2 803 MHz |
| Mémoire | 25 491 705 856 octets détectés, soit environ 23,7 GiB (machine annoncée 24 Go) |
| Mémoire libre au diagnostic | Environ 4,4 GiB |
| GPU dédié | NVIDIA GeForce MX350, 2 048 MiB de VRAM dédiée, pilote 32.0.15.8267, NVIDIA-SMI 582.67 |
| GPU intégré | Intel Iris Xe Graphics ; la mémoire reportée par Windows est partagée et ne doit pas être considérée comme 2 Go de VRAM dédiée |
| Disque C: | 213,64 GB au total, 21,43 GB libres |
| Disque D: | 261,72 GB au total, 114,33 GB libres |

## Logiciels

| Outil | Version / état |
|---|---|
| Git | 2.56.0.windows.4 |
| Python | 3.10.3 |
| Docker | Commande non trouvée ; disponibilité de Docker Desktop non confirmée |
| WSL | WSL 2.7.10.0 ; noyau 6.1.33.2-2 ; WSLg 1.0.73.2 |
| WSL distributions | Aucune distribution installée |
| WSL virtualisation | WSL 2 ne peut pas démarrer : virtualisation non activée selon `wsl --status` |
| Ollama | 0.40.25 |
| Modèles Ollama présents | `qwen3:1.7b` (1,4 GB), `qwen3:4b` (2,5 GB) |
| OpenCode | 2.6.3 |
| GitHub CLI | 2.104.0 ; compte `farah-ben-harb` connecté, compte actif |

## Interprétation et limites

- La MX350 à 2 Go de VRAM est une contrainte forte pour l'inférence locale ; la quantification et les contextes modestes seront probablement nécessaires.
- Les 24 Go de RAM aident l'exécution CPU ou l'offload partiel, mais la mémoire libre observée était faible au moment du diagnostic.
- C: est presque plein. Les modèles et artefacts volumineux ne doivent pas y être placés sans décision préalable ; D: dispose de davantage d'espace, mais son usage doit rester validé.
- Docker n'est pas disponible depuis le `PATH` et WSL n'est pas opérationnel ; aucun déploiement de conteneur n'a été tenté.
- La connexion GitHub CLI a été vérifiée en lecture seule. Aucun dépôt distant n'a été créé ni poussé.

## Recommandations initiales de modèles

Pour ce PC, commencer par les modèles déjà présents `qwen3:1.7b` et `qwen3:4b` afin de mesurer la latence et la qualité réelle avant tout téléchargement. Pour un futur essai de programmation, privilégier des modèles de code quantifiés de petite taille, typiquement autour de 1,5B à 4B paramètres ; ne pas supposer qu'un modèle plus grand sera utilisable sur 2 Go de VRAM. Le choix final devra dépendre de la licence, du contexte requis et d'un benchmark local reproductible.
