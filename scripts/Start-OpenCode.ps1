param([string]$Scenario = 'generation')
$ErrorActionPreference = 'Stop'
$python = Join-Path (Split-Path $PSScriptRoot -Parent) '.venv\Scripts\python.exe'
& $python -X utf8 (Join-Path $PSScriptRoot 'agents.py') opencode $Scenario
exit $LASTEXITCODE
