# Refresh IVAP Screen Guide — optional capture + rebuild HTML + verify PNGs
# Usage:
#   .\scripts\refresh-screen-guide.ps1              # build + verify only
#   .\scripts\refresh-screen-guide.ps1 -Light       # capture light + build + verify
#   .\scripts\refresh-screen-guide.ps1 -Light -FullCapture  # full capture batch (not retry only)

param(
    [switch]$Light,
    [switch]$FullCapture
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "IVAP Screen Guide refresh"
Write-Host "  Repo: $repoRoot"
Write-Host ""

if ($Light) {
    Write-Host "=== Capture (light theme) ==="
    & (Join-Path $repoRoot "scripts\capture-product-hub-screenshots.ps1") -Light
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} elseif ($FullCapture) {
    Write-Host "=== Capture (default theme) ==="
    & (Join-Path $repoRoot "scripts\capture-product-hub-screenshots.ps1")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host ""
Write-Host "=== Build HTML ==="
node (Join-Path $repoRoot "scripts\screen-guide\build-html.mjs")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "=== Verify screenshots ==="
node (Join-Path $repoRoot "scripts\screen-guide\verify-shots.mjs")
$verifyExit = $LASTEXITCODE

Write-Host ""
Write-Host "Output: docs\screen-guide\ivap-screen-guide.html"
Write-Host "Open:   python -m http.server 8768 --directory docs"
Write-Host "        http://localhost:8768/screen-guide/ivap-screen-guide.html"

if ($verifyExit -ne 0) {
    Write-Host ""
    Write-Host "Warning: some PAGES ids are missing PNG - see list above." -ForegroundColor Yellow
    exit $verifyExit
}
