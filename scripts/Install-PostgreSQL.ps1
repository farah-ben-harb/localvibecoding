$ErrorActionPreference = 'Stop'
$base = 'D:\localvibecoding-lab'
$url = 'https://get.enterprisedb.com/postgresql/postgresql-17.12-4-windows-x64-binaries.zip'
$expected = 'A8CC32B7B87F849FE02F53A07A08F5F3FEA1941BD607D347F1454E0502806A08'
if (Test-Path $base) { throw 'Dossier existant. Vérifier le cluster avant toute installation.' }
New-Item -ItemType Directory -Path $base | Out-Null
$acl = Get-Acl $base
$acl.SetAccessRuleProtection($true, $false)
foreach ($sid in [Security.Principal.WindowsIdentity]::GetCurrent().User.Value,'S-1-5-18','S-1-5-32-544') {
    $identity = [Security.Principal.SecurityIdentifier]::new($sid)
    $rule = [Security.AccessControl.FileSystemAccessRule]::new($identity,'FullControl','ContainerInherit,ObjectInherit','None','Allow')
    $acl.AddAccessRule($rule)
}
Set-Acl $base $acl
$archive = Join-Path $base 'postgres.zip'
curl.exe --fail --location --silent --show-error --max-time 600 --output $archive $url
if ($LASTEXITCODE -ne 0 -or (Get-FileHash $archive).Hash -ne $expected) {
    throw 'Téléchargement ou empreinte SHA-256 invalide.'
}
tar.exe -xf $archive -C $base pgsql/bin pgsql/share pgsql/lib
if ($LASTEXITCODE -ne 0) { throw 'Extraction échouée.' }
& (Join-Path $base 'pgsql\bin\postgres.exe') --version
