param([string]$Scenario = 'generation')
. "$PSScriptRoot\Stack.Common.ps1"
& $python -X utf8 (Join-Path $PSScriptRoot 'agents.py') opencode $Scenario
exit $LASTEXITCODE
