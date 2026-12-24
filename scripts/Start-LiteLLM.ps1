$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\python.exe'
$service = Join-Path $PSScriptRoot 'gateway.py'
if (!(Test-Path $python)) { throw 'Environnement .venv absent.' }
& $python -X utf8 (Join-Path $PSScriptRoot 'postgresql.py') check
if ($LASTEXITCODE -ne 0) { throw 'Vérifier PostgreSQL et les migrations.' }
if (Get-NetTCPConnection -LocalPort 4000 -State Listen -ErrorAction SilentlyContinue) {
    throw 'Port 4000 occupé.'
}
$ollama = @(Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue)
if (!$ollama -or ($ollama.LocalAddress -ne '127.0.0.1')) { throw 'Ollama doit écouter uniquement sur 127.0.0.1:11434.' }
$tags = Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -NoProxy -TimeoutSec 5
foreach ($tag in 'qwen3:1.7b','qwen3:4b') {
    if ($tag -notin $tags.models.name) { throw "Modèle absent $tag" }
}
$process = Start-Process -FilePath $python -ArgumentList "-E -s `"$service`"" -WorkingDirectory $root -WindowStyle Hidden -PassThru
for ($i = 0; $i -lt 180; $i++) {
    if ($process.HasExited) { throw 'Échec du démarrage LiteLLM.' }
    try {
        $status = Invoke-WebRequest 'http://127.0.0.1:4000/health/liveliness' -NoProxy -TimeoutSec 2
        $instance = Get-Content -Raw (Join-Path $root '.gateway\server.json') | ConvertFrom-Json
        $listener = Get-NetTCPConnection -LocalPort 4000 -State Listen
        if ($status.StatusCode -eq 200 -and $listener.OwningProcess -eq $instance.pid -and $listener.LocalAddress -eq '127.0.0.1') {
            Write-Output 'LiteLLM prêt sur 127.0.0.1:4000'
            return
        }
    } catch { Start-Sleep -Seconds 1 }
}
throw 'Délai de démarrage dépassé. Vérifier le service avec Test-LiteLLM.ps1.'
