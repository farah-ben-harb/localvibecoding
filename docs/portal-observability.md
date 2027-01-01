# Exploitation et supervision du portail

Le profil Ubuntu utilise deux collecteurs privés. Dans le processus agents, activer
`PORTAL_METRICS=1` et, pour les événements JSON, `PORTAL_METRICS_LOG=1`. Le second
processus `python -m monitoring.portal_metrics` reçoit les deux noms DNS, la CA
publique du portail, la preuve du canal interne et les trois paramètres de
coordination Redis (CA, mot de passe, marqueur). Il ne reçoit pas la clé maître.

```mermaid
flowchart LR
  A[Entrée agents] -->|9110| P[Prometheus privé]
  S[Sondes système] -->|9111| P
  V[vLLM facultatif] -->|8000| P
  P --> G[Grafana administrateur]
  P --> R[Règles de supervision]
```

Prometheus interroge les collecteurs toutes les 30 s. Utiliser
[la configuration dédiée](../monitoring/portal/prometheus.yml) avec
[les règles](../monitoring/portal/alerts.yml) dans le même répertoire. Lier
Prometheus à 127.0.0.1:9090. Importer [le tableau](../monitoring/portal/admin.json)
avec la source `lab-prometheus` dans une instance Grafana privée et authentifiée.
Restreindre le réseau de gestion et l'accès aux journaux. Définir la rétention
avec l'école. Le routage des alertes vers une astreinte reste à configurer.

| Mesure | Portée et interprétation |
| --- | --- |
| Disponibilité | GET /api/status via TLS, refus 401 attendu sur l'entrée agents sans clé, liveliness du worker et pg_isready. |
| Redis | Accès TLS authentifié, statut d'écriture AOF, comparaison du marqueur et de l'identifiant de démarrage. |
| HTTP | Requêtes arrivées au relais, ventilées par statut et famille de routes. Les refus précoces de Nginx restent hors périmètre. |
| Latence | Temps jusqu'à la fin du traitement ASGI. Le premier événement SSE utile approxime le TTFT côté client. |
| Tokens | Débit sur les champs d'usage effectivement transmis. Une réponse sans usage ne fournit aucun échantillon de tokens. |
| Ressources | CPU et RAM de l'hôte. GPU et VRAM uniquement si nvidia-smi répond. |
| vLLM | Activer PORTAL_VLLM=1 avec le moteur local. Le scrape filtre les familles et labels autorisés. Vérifier les noms sur la version retenue. |

L'absence de série représente une mesure indisponible. Les compteurs repartent
au redémarrage du relais. Les quotas restent gérés par LiteLLM et Redis.
Les événements JSON contiennent uniquement la catégorie de route, le statut
et la durée. Les labels excluent les identités, les requêtes et les secrets.

## Intervention

En cas d'alerte de coordination, suspendre les admissions, vérifier le stockage
et l'état AOF, puis suivre la [procédure Redis](adr/0013-portal-redis-coordination.md).
Pour la saturation, mesurer le débit, la file et la mémoire avant d'ajouter de la
charge. Les seuils de supervision sont provisoires. Vérifier les alertes avec
`promtool test rules monitoring/portal/alerts.test.yml`. Les tests synthétiques
couvrent l'indisponibilité, la mémoire et la perte de coordination. Le matériel
GPU et les notifications de production restent à qualifier.

[Référence des métriques vLLM](https://docs.vllm.ai/en/latest/design/metrics/)
