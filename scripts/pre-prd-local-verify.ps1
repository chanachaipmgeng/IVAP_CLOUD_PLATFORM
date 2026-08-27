# Pre-PRD local verify: containers + probes + smoke + screenshot coverage + HTML report
#
# Usage (repo root):
#   .\scripts\pre-prd-local-verify.ps1
#   .\scripts\pre-prd-local-verify.ps1 -SkipSmoke
#   .\scripts\pre-prd-local-verify.ps1 -CaptureFirst   # run Product Hub capture then report
#   .\scripts\pre-prd-local-verify.ps1 -BaseUrl "http://127.0.0.1:4250"

param(
    [string]$BaseUrl = $env:IVAP_BASE_URL,
    [string]$ApiBase = $env:IVAP_API_BASE,
    [switch]$SkipSmoke,
    [switch]$CaptureFirst,
    [switch]$ScreenshotsOnly
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

if (-not $BaseUrl) { $BaseUrl = "http://localhost:4200" }
if (-not $ApiBase) { $ApiBase = "http://localhost:8000" }

Write-Host "IVAP Pre-PRD local verify"
Write-Host "  Repo: $repoRoot"
Write-Host "  FE:   $BaseUrl"
Write-Host "  API:  $ApiBase"
Write-Host ""

if ($CaptureFirst) {
    Write-Host "=== Capturing Product Hub screenshots ==="
    & (Join-Path $repoRoot "scripts\capture-product-hub-screenshots.ps1") -BaseUrl $BaseUrl -ApiUrl "$ApiBase/api/v1"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$env:IVAP_BASE_URL = $BaseUrl
$env:IVAP_API_BASE = $ApiBase

$nodeArgs = @("scripts\pre-prd-verify\collect-and-report.mjs")
if ($SkipSmoke) { $nodeArgs += "--skip-smoke" }
if ($ScreenshotsOnly) { $nodeArgs += "--screenshots-only" }

node @nodeArgs
exit $LASTEXITCODE
