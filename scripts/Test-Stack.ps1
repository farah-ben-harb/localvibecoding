param([switch]$Inference, [switch]$Agents, [switch]$GitHub, [switch]$Quotas,
      [ValidateRange(1,2147483647)][int]$Issue = 15, [ValidateRange(1,2147483647)][int]$PullRequest = 14)
. "$PSScriptRoot\Stack.Common.ps1"
$stack = Get-Content -Raw -LiteralPath $manifest | ConvertFrom-Json
if ((Get-LabListener 5432) -ne $stack.postgres -or (Get-LabListener 4000) -ne $stack.gateway -or
    !(Get-LabListener 11434)) { throw 'Services indisponibles ou instances différentes.' }
& "$PSScriptRoot\Test-LiteLLM.ps1"
if (!$stack.light) {
    foreach ($port in 3000, 9090, 9108) {
        if (!(Get-LabListener $port)) { throw "Service indisponible sur $port" }
    }
    & "$PSScriptRoot\Test-Monitoring.ps1"
}
if ($Inference) {
    Assert-LabMemory
    Invoke-LabPython 'probe_metrics.py'
}
if ($GitHub) {
    Invoke-LabPython 'mcp_check.py' @('--github', '--issue', "$Issue", '--pr', "$PullRequest")
} else {
    Invoke-LabPython 'mcp_check.py'
}
if ($Agents) {
    foreach ($agent in 'opencode', 'claude-code') {
        Assert-LabMemory
        Invoke-LabPython 'mcp_agents.py' @($agent, 'get_project_summary', '--acceptance')
    }
}
if ($Quotas) {
    Assert-LabMemory
    Invoke-LabPython 'load_iam.py'
}
Write-Output 'Contrôles de la pile terminés.'
