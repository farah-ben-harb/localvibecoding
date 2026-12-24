$ErrorActionPreference = 'Stop'
$state = Join-Path (Split-Path $PSScriptRoot -Parent) '.gateway'
$marker = Join-Path $state 'server.json'
if (!(Test-Path $marker)) { Write-Output 'Service du projet arrêté.'; return }
$instance = Get-Content -Raw $marker | ConvertFrom-Json
if ($instance.stop -notmatch '^stop-[a-f0-9]{32}$') { throw 'Identifiant de service invalide.' }
$process = Get-CimInstance Win32_Process -Filter "ProcessId=$([int]$instance.pid)"
if (!$process -or !$process.CommandLine.Contains((Join-Path $PSScriptRoot 'gateway.py'))) {
    throw 'Processus du projet introuvable.'
}
New-Item -ItemType File -Path (Join-Path $state $instance.stop) -Force | Out-Null
for ($i = 0; $i -lt 30; $i++) {
    if (!(Test-Path $marker)) { Write-Output 'LiteLLM arrêté.'; return }
    Start-Sleep -Seconds 1
}
throw 'Arrêt en attente.'
