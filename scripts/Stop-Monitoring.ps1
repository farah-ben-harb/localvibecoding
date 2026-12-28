$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$state = Join-Path $root '.gateway'
$marker = Join-Path $state 'monitoring.json'
if (!(Test-Path $marker)) { Write-Output 'Supervision arrêtée.'; return }
$instance = Get-Content -Raw $marker | ConvertFrom-Json
if ($instance.stop -notmatch '^stop-monitoring-[a-f0-9]{32}$') { throw 'Identifiant invalide.' }
$process = Get-CimInstance Win32_Process -Filter "ProcessId=$([int]$instance.pid)"
if (!$process -or !$process.CommandLine.Contains((Join-Path $root 'monitoring\runner.py'))) {
    throw 'Superviseur du projet introuvable.'
}
New-Item -ItemType File -Path (Join-Path $state $instance.stop) -Force | Out-Null
for ($i = 0; $i -lt 45; $i++) {
    if (!(Test-Path $marker)) { Write-Output 'Supervision arrêtée.'; return }
    Start-Sleep -Seconds 1
}
throw 'Arrêt en attente.'
