# Enable Triton as the default YOLO path (Windows companion).
# Default is dry-run — no Docker/GPU required.
param(
    [switch]$DryRun = $true,
    [switch]$Execute,
    [string]$Weights = "yolov8n.pt",
    [switch]$ApplyEnv
)

if ($Execute) { $DryRun = $false }

$Root = Split-Path -Parent $PSScriptRoot
Write-Host "=== enable Triton YOLO — weights=$Weights dry_run=$DryRun ==="
Write-Host "1. Export ONNX (worker image) into triton/model_repository"
Write-Host "2. Set INFERENCE_BACKEND=triton ; TRITON_YOLO_WEIGHT=$Weights"
Write-Host "3. docker compose --profile triton up -d triton ; docker compose up -d worker"
Write-Host "See docs/triton-default-path.md"

if ($DryRun) {
    Write-Host "`nDRY-RUN: no containers touched, .env unchanged."
    exit 0
}

if ($ApplyEnv) {
    $envFile = Join-Path $Root ".env"
    if (-not (Test-Path $envFile)) { New-Item -ItemType File -Path $envFile | Out-Null }
    $map = @{
        INFERENCE_BACKEND = "triton"
        TRITON_YOLO_WEIGHT = $Weights
    }
    $lines = @(Get-Content $envFile -ErrorAction SilentlyContinue)
    foreach ($k in $map.Keys) {
        $found = $false
        $lines = $lines | ForEach-Object {
            if ($_ -match "^$k=") { $found = $true; "$k=$($map[$k])" } else { $_ }
        }
        if (-not $found) { $lines += "$k=$($map[$k])" }
    }
    $lines | Set-Content $envFile
    Write-Host "Updated $envFile"
}

docker compose --profile triton up -d triton
docker compose up -d worker
