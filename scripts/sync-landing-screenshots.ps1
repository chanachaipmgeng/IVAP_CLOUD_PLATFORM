# Copy latest Product Hub captures into landing page assets.
# Usage (from repo root):
#   .\scripts\sync-landing-screenshots.ps1
# Prerequisite: docs/product-hub/screenshots/*.png (run capture-product-hub-screenshots.ps1 first)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$srcDir = Join-Path $repoRoot "docs\product-hub\screenshots"
$destDir = Join-Path $repoRoot "frontend\apps\frontend\src\assets\landing"

# landing filename -> product-hub screenshot id (.png)
# Keep in sync with imageUrl paths in landing.models.ts (LANDING_FEATURES / GALLERY / ML_STEPS).
$map = [ordered]@{
    "command-center.png"        = "command-center.png"
    "live-wall.png"             = "live-wall.png"
    "live-stream.png"           = "live-stream.png"
    "face-monitor.png"          = "face-monitor.png"
    "dashboard.png"             = "dashboard.png"
    "analytics.png"             = "analytics.png"
    "events.png"                = "events.png"
    "pipelines.png"             = "pipelines.png"
    "cameras-list.png"          = "cameras-list.png"
    "users.png"                 = "users.png"
    "playback.png"              = "playback.png"
    "settings-integration.png"  = "settings-integration.png"
    "ai-studio.png"             = "ai-studio-training.png"
    "ai-studio-training.png"    = "ai-studio-training.png"
    "ai-studio-datasets.png"    = "ai-studio-datasets.png"
    "ai-studio-playground.png"  = "ai-studio-playground.png"
    "ai-models.png"             = "ai-models.png"
    "superadmin-companies.png"  = "superadmin-companies.png"
}

if (-not (Test-Path $srcDir)) {
    Write-Error "Missing source folder: $srcDir"
}

New-Item -ItemType Directory -Force -Path $destDir | Out-Null

$copied = 0
$missing = @()

foreach ($entry in $map.GetEnumerator()) {
    $destName = $entry.Key
    $srcName = $entry.Value
    $srcPath = Join-Path $srcDir $srcName
    $destPath = Join-Path $destDir $destName

    if (-not (Test-Path $srcPath)) {
        $missing += $srcName
        continue
    }

    Copy-Item -Path $srcPath -Destination $destPath -Force
    Write-Host "  $destName <- $srcName"
    $copied++
}

Write-Host ""
Write-Host "Synced $copied file(s) -> $destDir"

if ($missing.Count -gt 0) {
    Write-Warning "Missing source captures: $($missing -join ', ')"
    exit 1
}
