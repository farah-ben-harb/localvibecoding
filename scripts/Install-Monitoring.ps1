$ErrorActionPreference = 'Stop'
$base = 'D:\localvibecoding-lab'
$root = Join-Path $base 'monitoring'
if (!(Test-Path $base) -or !(Get-Acl $base).AreAccessRulesProtected) {
    throw 'Vérifier le répertoire protégé du laboratoire sur D:.'
}
if ((Get-PSDrive D).Free -lt 5GB) { throw 'Espace disque insuffisant.' }
if (Get-NetTCPConnection -LocalPort 3000,9090,9108 -State Listen -ErrorAction SilentlyContinue) {
    throw 'Un port de supervision est déjà occupé.'
}
if ((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory -lt 2MB) {
    throw 'Moins de 2 Gio de RAM libre.'
}
if (Test-Path $root) { throw 'Installation existante à vérifier.' }
New-Item -ItemType Directory -Path $root | Out-Null
$packages = @(
    @{
        Name = 'prometheus'
        Url = 'https://github.com/prometheus/prometheus/releases/download/v3.17.0/prometheus-3.17.0.windows-amd64.zip'
        Hash = '855e5b8faef5b332da9ee49dd18cb14eaa8e215cdccf0a7e54c3f24cec39f3d9'
    },
    @{
        Name = 'grafana'
        Url = 'https://dl.grafana.com/grafana/release/13.4.1/grafana_13.4.1_50820429376_windows_amd64.tar.gz'
        Hash = '01e7d5df278d1da4d50d26c22dc32d384723cdde177685500e3e2d8fe56a5dbc'
    }
)
foreach ($package in $packages) {
    $archive = Join-Path $root ([IO.Path]::GetFileName($package.Url))
    curl.exe --fail --location --proto '=https' --proto-redir '=https' --silent --show-error --max-time 600 --output $archive $package.Url
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash $archive -Algorithm SHA256).Hash -ne $package.Hash) {
        throw "Archive ou empreinte invalide pour $($package.Name)."
    }
    Write-Output "$($package.Name) SHA-256 vérifié"
    $folder = Join-Path $root $package.Name
    New-Item -ItemType Directory -Path $folder | Out-Null
    tar.exe -xf $archive -C $folder --strip-components 1
    if ($LASTEXITCODE -ne 0) { throw 'Extraction échouée.' }
}
& (Join-Path $root 'prometheus\prometheus.exe') --version
& (Join-Path $root 'grafana\bin\grafana.exe') --version
