$ErrorActionPreference = 'Stop'
$files = @(Get-ChildItem -LiteralPath scripts,.github/ci -File -Filter '*.ps1' -Recurse)
if (!$files) { throw 'No PowerShell files' }
foreach ($file in $files) {
    $tokens = $errors = $null
    [System.Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$tokens, [ref]$errors) | Out-Null
    if ($errors) { throw "Invalid syntax in $($file.Name)" }
}
Write-Output "$($files.Count) scripts parsed"
