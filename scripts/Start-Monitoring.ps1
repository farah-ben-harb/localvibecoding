$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = Join-Path $root '.venv\Scripts\python.exe'
$runner = Join-Path $root 'monitoring\runner.py'
if (Test-Path (Join-Path $root '.gateway\monitoring.json')) { throw 'Supervision déjà déclarée.' }
$process = Start-Process -FilePath $python -ArgumentList "-I -B `"$runner`"" -WorkingDirectory $root -WindowStyle Hidden -PassThru
for ($i = 0; $i -lt 120; $i++) {
    if ($process.HasExited) { throw 'Échec du démarrage. Contrôler les ports, la RAM et les prérequis.' }
    try {
        foreach ($url in 'http://127.0.0.1:9090/-/ready','http://127.0.0.1:3000/api/health','http://127.0.0.1:9108/metrics') {
            Invoke-WebRequest $url -NoProxy -TimeoutSec 10 | Out-Null
        }
        Write-Output 'Prometheus, Grafana et exporteur prêts sur 127.0.0.1.'
        return
    } catch { Start-Sleep -Seconds 1 }
}
throw 'Délai dépassé. Vérifier la supervision et utiliser Stop-Monitoring.ps1.'
