param([string]$Scenario = 'generation')
. "$PSScriptRoot\Stack.Common.ps1"
& $python -X utf8 (Join-Path $PSScriptRoot 'agents.py') claude-code $Scenario
exit $LASTEXITCODE
