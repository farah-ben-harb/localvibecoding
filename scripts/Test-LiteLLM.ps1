. "$PSScriptRoot\Stack.Common.ps1"
foreach ($port in 11434,5432,4000) {
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
    if (!$listeners -or ($listeners.LocalAddress -ne '127.0.0.1')) { throw "Écoute inattendue sur $port" }
    Write-Output "127.0.0.1:$port"
}
& $python -X utf8 (Join-Path $PSScriptRoot 'postgresql.py') check
if ($LASTEXITCODE -ne 0) { throw 'Vérification PostgreSQL échouée.' }
& $python -X utf8 (Join-Path $PSScriptRoot 'check_gateway.py') @args
if ($LASTEXITCODE -ne 0) { throw 'Vérification LiteLLM échouée.' }
