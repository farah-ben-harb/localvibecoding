$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$state = Join-Path $root '.gateway'
$manifest = Join-Path $state 'stack.json'
$python = Join-Path $root '.venv312\Scripts\python.exe'

function Get-LabListener([int]$Port) {
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
    if ($listeners.Count -gt 1 -or ($listeners.Count -eq 1 -and $listeners[0].LocalAddress -ne '127.0.0.1')) {
        throw "Écoute non conforme sur $Port"
    }
    if ($listeners.Count) { return $listeners[0].OwningProcess }
}

function Assert-LabMemory([int]$Minimum = 3072) {
    $free = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024
    if ($free -lt $Minimum) { throw "RAM disponible sous $Minimum Mio" }
}

function Save-LabState($Stack) {
    $pending = "$manifest.pending"
    $Stack | ConvertTo-Json -Compress | Set-Content -LiteralPath $pending -Encoding utf8
    [System.IO.File]::Move($pending, $manifest, $true)
}

function Invoke-LabPython([string]$Script, [string[]]$Arguments) {
    & $python -X utf8 (Join-Path $PSScriptRoot $Script) @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Échec de $Script" }
}

function Get-LabPostgresId {
    $file = 'D:\localvibecoding-lab\data\postmaster.pid'
    if (Test-Path -LiteralPath $file) { return [int](Get-Content -LiteralPath $file -TotalCount 1) }
}
