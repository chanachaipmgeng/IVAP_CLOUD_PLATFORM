<#
.SYNOPSIS
  Generate a locally-trusted TLS cert (mkcert) so phones on the LAN can open the
  app over HTTPS and use the browser camera (getUserMedia needs a secure context).

.DESCRIPTION
  1. Locates/installs mkcert, installs its local CA into the Windows trust store.
  2. Detects the LAN IPv4 (or use -Ip) and issues frontend/certs/{cert,key}.pem
     valid for that IP + localhost + 127.0.0.1.
  3. Prints the rootCA path to install on the phone + next steps.

  Then run:
    docker compose -f docker-compose.yml -f docker-compose.https.yml up -d frontend

.PARAMETER Ip
  Override the auto-detected LAN IP (e.g. 192.168.1.101).
#>
param([string]$Ip)

$ErrorActionPreference = 'Stop'
$repo    = Split-Path -Parent $PSScriptRoot
$certDir = Join-Path $repo 'frontend\certs'

function Find-Mkcert {
    $cmd = Get-Command mkcert -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $pkg = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Recurse -Filter 'mkcert*.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($pkg) { return $pkg.FullName }
    Write-Host 'mkcert not found — installing via winget...' -ForegroundColor Yellow
    winget install FiloSottile.mkcert --accept-source-agreements --accept-package-agreements --silent | Out-Null
    $pkg = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Recurse -Filter 'mkcert*.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $pkg) { throw 'mkcert install failed' }
    return $pkg.FullName
}

if (-not $Ip) {
    $Ip = (Get-NetIPAddress -AddressFamily IPv4 |
        Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.|172\.(1[6-9]|2[0-9]|3[0-1])\.)' -and $_.PrefixOrigin -ne 'WellKnown' } |
        Sort-Object { $_.InterfaceAlias -notmatch 'Wi-Fi|Ethernet' } |
        Select-Object -First 1).IPAddress
}
if (-not $Ip) { throw 'Could not detect a LAN IPv4 — pass -Ip 192.168.x.x' }

$mkcert = Find-Mkcert
Write-Host "mkcert : $mkcert"
Write-Host "LAN IP : $Ip"

& $mkcert -install
New-Item -ItemType Directory -Force -Path $certDir | Out-Null
& $mkcert -cert-file (Join-Path $certDir 'cert.pem') -key-file (Join-Path $certDir 'key.pem') $Ip localhost 127.0.0.1

$caRoot = (& $mkcert -CAROOT).Trim()
# Publish the (public) root CA next to the leaf so nginx can serve it for download.
Copy-Item (Join-Path $caRoot 'rootCA.pem') (Join-Path $certDir 'rootCA.pem') -Force

Write-Host ''
Write-Host '=== Done ===' -ForegroundColor Green
Write-Host "Certs   : $certDir\{cert,key,rootCA}.pem"
Write-Host ''
Write-Host 'Next:' -ForegroundColor Cyan
Write-Host '  docker compose -f docker-compose.yml -f docker-compose.https.yml up -d frontend'
Write-Host "  On the phone: open https://${Ip}:8443/rootCA.pem (proceed past the one-time warning) to download the CA,"
Write-Host '               then install it: Settings > Security > Install a certificate > CA certificate.'
Write-Host "  Then browse:  https://${Ip}:8443"
