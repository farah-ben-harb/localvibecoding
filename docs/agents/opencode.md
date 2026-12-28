# OpenCode 2.6.3

Le lanceur utilise le binaire Windows déjà installé par `@opencode/cli`. Le profil V2 configure le fournisseur `@opencode/ai/providers/openai-compatible` à l’adresse `http://127.0.0.1:4000/v1`. Une politique autorise uniquement `lab/local-qwen-1.7b`. La clé virtuelle OpenCode est chargée en mémoire dans `LAB_OPENCODE_KEY` depuis DPAPI.

```powershell
.\scripts\Start-OpenCode.ps1 generation
.\scripts\Start-OpenCode.ps1 all
```

Le client utilise un serveur privé `--standalone` et un profil neuf par scénario. Le script désactive le partage, les mises à jour, les agents de titre et de résumé, la recherche web et les snapshots. L’accès en lecture se limite à `sample.py` pour la lecture et la correction. Les autres tâches suppriment aussi cette permission. L’agent dispose d’un à trois tours selon le scénario.

OpenCode sonde Ollama automatiquement. Le premier essai a montré des connexions à 11434. Le profil de test pointe cette découverte vers un port local inutilisé et interdit ce fournisseur. Les campagnes suivantes ont montré le port 4000 et les connexions internes du client. L’échantillonnage réseau reste ponctuel.

La réponse peut contenir un marqueur `</think>`. Le vérificateur isole automatiquement la réponse finale et contrôle la fonction intacte. Les résultats restent préliminaires.

Références [fournisseurs V2](https://opencode.ai/docs/providers/), [politiques](https://opencode.ai/docs/policies/) et [agents](https://opencode.ai/docs/agents/).
