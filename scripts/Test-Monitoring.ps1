param([ValidateSet(0,30,60)][int]$Seconds = 0)
. "$PSScriptRoot\Stack.Common.ps1"
& $python -I -B -X utf8 (Join-Path $root 'monitoring\check.py') --seconds $Seconds
if ($LASTEXITCODE -ne 0) { throw 'Échec de la vérification.' }
