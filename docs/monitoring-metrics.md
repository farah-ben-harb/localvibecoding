# Métriques et requêtes PromQL

Les valeurs proviennent des collectes en cours. Les tableaux affichent par défaut la dernière heure et se rafraîchissent toutes les 30 s. Les fichiers de benchmark des phases précédentes restent séparés.

## LLM Gateway

| Série | Mesure | Labels |
|---|---|---|
| `lab_gateway_requests_total` | Nombre de requêtes d’inférence enregistrées | `model`, `status` |
| `lab_gateway_duration_seconds` | Histogramme de durée HTTP en secondes | `model` |
| `lab_gateway_ttft_seconds` | Histogramme du délai avant le premier fragment visible en streaming, en secondes | `model` |
| `lab_gateway_tokens_total` | Tokens cumulés par le callback LiteLLM depuis le démarrage du proxy | `model`, `direction` |

Les durées couvrent les échanges mesurés par la passerelle, y compris les refus d’authentification. Elles incluent le chargement éventuel du modèle. La durée d’inférence du moteur seul requiert les compteurs d’Ollama. Le TTFT est absent pour une réponse sans fragment visible. Les rejets avant instrumentation, les appels d’administration et les sondes de santé sont hors des compteurs d’inférence.

```promql
sum by (model) (rate(lab_gateway_requests_total[5m]))
rate(lab_gateway_duration_seconds_sum[5m]) / rate(lab_gateway_duration_seconds_count[5m])
rate(lab_gateway_ttft_seconds_sum[5m]) / rate(lab_gateway_ttft_seconds_count[5m])
sum by (status) (increase(lab_gateway_requests_total{status=~"401|403|429|5xx"}[5m]))
lab_gateway_tokens_total
rate(lab_gateway_tokens_total[5m])
```

Les alias configurés et la catégorie `other` bornent les séries. `5xx` regroupe les codes 500 à 599. Les directions sont `input` et `output`. L’absence de compteur natif donne une série absente. La première valeur d’un compteur de tokens peut arriver après la première requête. Dans ce cas, le total reste lisible et le débit nécessite des échantillons supplémentaires.

## Infrastructure

| Série | Unité et source |
|---|---|
| `lab_cpu_percent` | Pourcentage CPU global entre deux mesures psutil |
| `lab_ram_bytes` | Octets disponibles et utilisés, calculés par différence avec le total |
| `lab_disk_bytes` | Octets libres et utilisés sur C: et D: |
| `lab_gpu_percent` | Pourcentage d’utilisation du premier GPU NVIDIA |
| `lab_vram_bytes` | Octets utilisés, libres et totaux, conversion des Mio de NVIDIA |
| `lab_gpu_temperature_celsius` | Température en °C |
| `lab_gpu_available` | 1 si au moins une donnée NVIDIA est disponible, 0 sinon |
| `lab_service_up` | 1 si la sonde répond, 0 en cas d’échec |
| `up` | État de la collecte par cible Prometheus |

```promql
lab_ram_bytes{state="available"} / 1024^3
lab_disk_bytes{state="free"} / 1024^3
100 * lab_vram_bytes{state="used"} / ignoring(state) lab_vram_bytes{state="total"}
lab_service_up or up{job="lab"} or up{job="prometheus"}
```

Le pilote peut réserver une partie de la VRAM. Les valeurs libres et utilisées proviennent directement de `nvidia-smi`. Une valeur manquante est marquée `NaN`. La sonde PostgreSQL utilise `pg_isready`, qui vérifie la disponibilité du serveur. L’état de LiteLLM correspond à sa route de vivacité. Ces sondes ne garantissent pas la réussite d’une inférence.

## Agents et MCP

`lab_mcp_calls_total` compte les appels par `tool` et `outcome`. Les sept outils autorisés et la catégorie `unknown` bornent les noms. Les résultats distinguent les succès `ok`, les refus légitimes `denied` et les erreurs `error`. L’histogramme `lab_mcp_duration_seconds` convertit les millisecondes du serveur en secondes. Il couvre la durée interne et exclut le démarrage du client.

```promql
sum by (outcome) (lab_mcp_calls_total)
100 * sum(rate(lab_mcp_calls_total{outcome="ok"}[5m])) / sum(rate(lab_mcp_calls_total[5m]))
rate(lab_mcp_duration_seconds_sum[5m]) / rate(lab_mcp_duration_seconds_count[5m])
increase(lab_mcp_calls_total{outcome="denied"}[5m])
```

Le taux de réussite inclut tous les appels au dénominateur. Sans appel, le ratio est indéfini. Les compteurs d’événements repartent à zéro au redémarrage de l’exporteur. Les séries antérieures persistent dans Prometheus. Les fonctions `rate` et `increase` tiennent compte des remises à zéro et extrapolent sur la fenêtre. Pour un essai court, comparer les relevés bruts avant et après l’exercice.
