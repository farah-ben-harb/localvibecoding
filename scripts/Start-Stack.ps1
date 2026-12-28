param([switch]$Light)
. "$PSScriptRoot\Stack.Common.ps1"

if (!(Test-Path -LiteralPath $python)) { throw 'Installer le profil Python 3.12 du laboratoire.' }
if (Test-Path -LiteralPath $manifest) { throw 'Pile déjà déclarée. Utiliser Test-Stack.ps1.' }
Assert-LabMemory
$ports = @(4000, 5432)
if (!$Light) { $ports += 3000, 9090, 9108 }
foreach ($port in $ports) {
    if (Get-LabListener $port) { throw "Port $port déjà occupé" }
}
foreach ($name in 'server.json', 'monitoring.json') {
    if (Test-Path -LiteralPath (Join-Path $state $name)) { throw "Marqueur existant $name" }
}
if (Get-LabPostgresId) { throw 'Cluster PostgreSQL déjà actif ou à vérifier.' }
$ollama = Get-LabListener 11434
$stack = [ordered]@{ light = [bool]$Light; ollama = 0; postgres = 0; gateway = 0; monitoring = 0 }
$handle = [System.IO.File]::Open($manifest, 'CreateNew', 'Write', 'None')
$handle.Dispose()
Save-LabState $stack
try {
    if (!$ollama) {
        $exe = (Get-Command ollama.exe -CommandType Application).Source
        $proc = Start-Process -FilePath $exe -ArgumentList 'serve' -WindowStyle Hidden -PassThru -Environment @{
            OLLAMA_HOST = '127.0.0.1:11434'
            OLLAMA_NO_CLOUD = '1'
        }
        $stack.ollama = $proc.Id
        Save-LabState $stack
        for ($i = 0; $i -lt 30; $i++) {
            if ($proc.HasExited) { throw 'Échec du lancement Ollama.' }
            if ((Get-LabListener 11434) -eq $proc.Id) { break }
            Start-Sleep -Seconds 1
        }
        if ((Get-LabListener 11434) -ne $proc.Id) { throw 'Ollama indisponible.' }
    }
    Invoke-RestMethod 'http://127.0.0.1:11434/api/version' -TimeoutSec 5 -NoProxy | Out-Null
    Invoke-LabPython 'postgresql.py' 'start'
    $stack.postgres = Get-LabPostgresId
    Save-LabState $stack
    Assert-LabMemory
    try {
        & "$PSScriptRoot\Start-LiteLLM.ps1"
    } finally {
        $marker = Join-Path $state 'server.json'
        if (Test-Path -LiteralPath $marker) {
            $stack.gateway = (Get-Content -Raw -LiteralPath $marker | ConvertFrom-Json).pid
            Save-LabState $stack
        }
    }
    if (!$Light) {
        Assert-LabMemory
        try {
            & "$PSScriptRoot\Start-Monitoring.ps1"
        } finally {
            $marker = Join-Path $state 'monitoring.json'
            if (Test-Path -LiteralPath $marker) {
                $stack.monitoring = (Get-Content -Raw -LiteralPath $marker | ConvertFrom-Json).pid
                Save-LabState $stack
            }
        }
    }
    Write-Output 'Pile disponible. Aucun chargement de modèle demandé.'
} catch {
    & "$PSScriptRoot\Stop-Stack.ps1"
    throw
}
