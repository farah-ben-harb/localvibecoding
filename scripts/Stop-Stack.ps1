. "$PSScriptRoot\Stack.Common.ps1"
if (!(Test-Path -LiteralPath $manifest)) { Write-Output 'Aucune pile gérée.'; return }
$stack = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
if ($stack.monitoring) {
    $current = Get-Content -Raw (Join-Path $state 'monitoring.json') | ConvertFrom-Json
    if ($current.pid -ne $stack.monitoring) { throw 'Superviseur différent.' }
    & "$PSScriptRoot\Stop-Monitoring.ps1"
    $stack.monitoring = 0
    Save-LabState $stack
}
if ($stack.gateway) {
    $current = Get-Content -Raw (Join-Path $state 'server.json') | ConvertFrom-Json
    if ($current.pid -ne $stack.gateway) { throw 'Passerelle différente.' }
    & "$PSScriptRoot\Stop-LiteLLM.ps1"
    $stack.gateway = 0
    Save-LabState $stack
}
if ($stack.postgres) {
    if ((Get-LabPostgresId) -ne $stack.postgres -or (Get-LabListener 5432) -ne $stack.postgres) {
        throw 'Cluster différent.'
    }
    Invoke-LabPython 'postgresql.py' 'stop'
    $stack.postgres = 0
    Save-LabState $stack
}
if ($stack.ollama) {
    $proc = Get-Process -Id $stack.ollama -ErrorAction SilentlyContinue
    if ($proc) {
        if ($proc.Path -ne (Get-Command ollama.exe -CommandType Application).Source -or
            (Get-LabListener 11434) -ne $proc.Id) { throw 'Instance Ollama différente.' }
        $models = Invoke-RestMethod 'http://127.0.0.1:11434/api/ps' -NoProxy -TimeoutSec 5
        if ($models.models.Count) { throw 'Décharger les modèles avant de fermer cette instance.' }
        Stop-Process -InputObject $proc
        if (!$proc.WaitForExit(10000)) { throw 'Arrêt Ollama en attente.' }
    }
}
Remove-Item -LiteralPath $manifest
Write-Output 'Pile arrêtée.'
