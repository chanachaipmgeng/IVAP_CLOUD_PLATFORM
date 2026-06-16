# Bootstrap น้ำหนัก PPE ใน models/ (yolov8n + ติดตั้ง ivap_th_ppe_core หลังเทรน)
# ใช้จาก repo root

param(
    [switch]$CheckOnly,
    [switch]$Force,
    [string]$InstallPpeCore,
    [string]$ModelsDir
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $repoRoot "backend"

$argsList = @()
if ($CheckOnly) { $argsList += "--check-only" }
if ($Force) { $argsList += "--force" }
if ($InstallPpeCore) { $argsList += "--install-ppe-core"; $argsList += $InstallPpeCore }
if ($ModelsDir) { $argsList += "--models-dir"; $argsList += $ModelsDir }

$apiRunning = docker compose -f (Join-Path $repoRoot "docker-compose.yml") ps api --format "{{.State}}" 2>$null
if ($apiRunning -match "running") {
    Write-Host "Running in api container..."
    docker compose -f (Join-Path $repoRoot "docker-compose.yml") exec -T api python -m scripts.bootstrap_ppe_models @argsList
    exit $LASTEXITCODE
}

Push-Location $backend
try {
    if (Test-Path ".venv\Scripts\Activate.ps1") { . .venv\Scripts\Activate.ps1 }
    python -m scripts.bootstrap_ppe_models @argsList
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
