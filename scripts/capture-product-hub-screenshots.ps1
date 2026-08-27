# Capture IVAP Product Hub UI screenshots into docs/product-hub/screenshots/
# Usage:
#   .\scripts\capture-product-hub-screenshots.ps1
#   .\scripts\capture-product-hub-screenshots.ps1 -BaseUrl "http://localhost:4200"
#   .\scripts\capture-product-hub-screenshots.ps1 -FullChrome   # include sidebar + header
#   .\scripts\capture-product-hub-screenshots.ps1 -Light         # light theme

param(
    [string]$BaseUrl = $env:IVAP_BASE_URL,
    [string]$ApiUrl = $env:IVAP_API_URL,
    [switch]$FullChrome,
    [switch]$Light
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$scriptDir = Join-Path $repoRoot "scripts\product-hub-screenshots"

if (-not $BaseUrl) { $BaseUrl = "http://localhost:4200" }
if (-not $ApiUrl) { $ApiUrl = "http://localhost:8000/api/v1" }

Write-Host "IVAP Product Hub screenshots"
Write-Host "  Repo:     $repoRoot"
Write-Host "  Frontend: $BaseUrl"
Write-Host "  API:      $ApiUrl"
Write-Host ""

Push-Location $scriptDir
try {
    if (-not (Test-Path "node_modules")) {
        Write-Host "Installing npm dependencies..."
        npm install
    }

    $playwrightCli = Join-Path $scriptDir "node_modules\.bin\playwright.cmd"
    if (Test-Path $playwrightCli) {
        Write-Host "Ensuring Chromium for Playwright..."
        & $playwrightCli install chromium
    } else {
        Write-Host "Installing Playwright Chromium..."
        npx playwright install chromium
    }

    $env:IVAP_BASE_URL = $BaseUrl
    $env:IVAP_API_URL = $ApiUrl
    if ($FullChrome) {
        $env:IVAP_CONTENT_ONLY = "0"
    } elseif (-not $env:IVAP_CONTENT_ONLY) {
        $env:IVAP_CONTENT_ONLY = "1"
    }
    if ($Light) {
        $env:IVAP_THEME = "light"
    } else {
        Remove-Item Env:IVAP_THEME -ErrorAction SilentlyContinue
    }
    Remove-Item Env:IVAP_CAPTURE_ONLY -ErrorAction SilentlyContinue
    Remove-Item Env:IVAP_SKIP_SUPER -ErrorAction SilentlyContinue
    node capture.mjs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}

Write-Host ""
Write-Host "Refresh: docs\product-hub\ivap-product-overview.html"
