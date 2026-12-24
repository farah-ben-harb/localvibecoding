# ADR 0001 — LiteLLM natif sous Windows et protection de la clé par DPAPI

Décision validée techniquement en phase 3. [Issue #1](https://github.com/farah-ben-harb/localvibecoding/issues/1) · [Rapport de validation](../gateway-validation.md)

## Contexte

Le Dell Vostro 15 3510 fonctionne sous Windows 11 avec un i7-1165G7, 24 Gio de RAM et une MX350 de 2 Gio de VRAM. La virtualisation est désactivée. Ollama sert déjà les modèles sur la boucle locale. Le laboratoire a besoin d’une API commune, authentifiée et reproductible.

## Options

- Appeler Ollama directement réduit les intermédiaires, mais chaque client doit gérer le routage et les contrôles d’accès.
- Un proxy conteneurisé facilite l’isolation. Cette option dépend ici de Docker et d’une virtualisation opérationnelle.
- LiteLLM natif réutilise Python et Ollama sur le poste. Cette option permet de vérifier les contrôles d’accès avec les ressources disponibles.

## Décision

Exécuter LiteLLM Proxy 1.115.0 dans `.venv` avec Python 3.10.3 x64 et Uvicorn. Écouter sur `127.0.0.1:4000` et router les deux alias vers Ollama sur `127.0.0.1:11434`. Limiter les routes à la santé, aux modèles et au chat textuel. Désactiver les journaux de conversation et la télémétrie.

Générer une clé maître aléatoire de 32 octets et la chiffrer avec Windows DPAPI pour le compte courant. Conserver le fichier chiffré dans `.gateway/` hors Git. Le serveur injecte la clé dans son environnement au démarrage. L’usage est réservé à l’administration et aux tests.

## Conséquences

- Le benchmark favorise le 1.7B pour les échanges interactifs. Le 4B reste secondaire. Les 2 Gio de VRAM limitent la part du modèle chargée sur le GPU. Le 1.7B a utilisé une répartition CPU/GPU de 67 %/33 % lors du contrôle.
- Sur six paires de requêtes courtes, la latence médiane atteint 145,72 ms en direct et 182,67 ms via LiteLLM. L’écart médian apparié de 47,05 ms inclut la variabilité de l’inférence.
- DPAPI lie le secret au compte Windows. Un processus exécuté sous ce compte peut le déchiffrer. Une nouvelle installation doit générer sa propre clé. Ollama reste accessible directement aux processus locaux.
- En l’absence de PostgreSQL, les clés virtuelles par agent, la rotation planifiée et les budgets persistants sont indisponibles. Réexaminer l’authentification avant de connecter des agents et la stratégie de déploiement si le matériel évolue.
