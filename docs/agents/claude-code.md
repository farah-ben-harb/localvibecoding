# Claude Code 2.1.358

Installation locale via le paquet npm officiel. Le client natif Windows est livré par la dépendance optionnelle x64. Node.js 24.18.0 et Git Bash sont disponibles.

```powershell
npm.cmd install --prefix .gateway\claude --cache .gateway\npm --registry=https://registry.npmjs.org --no-audit --no-fund --save-exact @anthropic-ai/claude-code@2.1.358
.\.gateway\claude\node_modules\@anthropic-ai\claude-code-win32-x64\claude.exe --version
.\scripts\Start-ClaudeCode.ps1 generation
```

Le lanceur injecte `ANTHROPIC_AUTH_TOKEN` depuis DPAPI, `ANTHROPIC_BASE_URL=http://127.0.0.1:4000` et `ANTHROPIC_MODEL=local-qwen-4b`. Les alias auxiliaires Haiku, Sonnet, Opus, Fable et les sous-agents pointent vers le même modèle. Le profil est isolé. Le mode `--bare` de cette version exige un autre mécanisme d’authentification. Le script utilise le mode non interactif avec `dontAsk`, sans persistance des sessions, avec la configuration MCP stricte et les communications non essentielles désactivées.

Les appels réels à la passerelle locale ont reçu HTTP 200 avec la clé virtuelle. L’inférence utilise Ollama. Le modèle présente une forte pression mémoire et des délais élevés. Les tests limitent les tours à un ou deux, avec une limite de 90 secondes. Le client peut lire uniquement `sample.py` pour les scénarios concernés. Aucun shell ni outil de modification n’est autorisé.

Références [installation](https://code.claude.com/docs/en/setup), [passerelles](https://code.claude.com/docs/en/llm-gateway-connect), [variables](https://code.claude.com/docs/en/env-vars) et [modèles](https://code.claude.com/docs/en/model-config).
