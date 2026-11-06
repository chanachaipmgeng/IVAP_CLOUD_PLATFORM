# เริ่มใหม่หมดเลย: ลบ stack IVAP แล้วรัน Docker ใหม่ (DB ใน Docker = pgvector/vector-512)
# ใช้: .\scripts\fresh-start-docker.ps1   หรือ   .\scripts\fresh-start-docker.ps1 -EnvFile .env.prod
param(
    [string] $EnvFile = ".env.local"
)
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path $PSScriptRoot -Parent
Set-Location $ProjectRoot
$envPath = Join-Path $ProjectRoot $EnvFile
if (-not (Test-Path $envPath)) {
    Write-Error "Env file not found: $envPath. Create it with DB_PASSWORD, SECRET_KEY, DB_USER=ivap_user, DB_NAME=ivap_dev"
}
Write-Host "Using env file: $EnvFile" -ForegroundColor Cyan
Write-Host "Step 1: Stopping and removing containers, networks, volumes..." -ForegroundColor Yellow
docker compose -f docker-compose.prod.yml --env-file $EnvFile down -v
Write-Host "Step 2: (Optional) Removing IVAP images to force full rebuild..." -ForegroundColor Yellow
docker rmi ivap_api:latest ivap_web:latest ivap_ai:latest 2>$null
docker image prune -f 2>$null
Write-Host "Step 3: Starting fresh stack (DB in Docker with pgvector + backup_data.sql)..." -ForegroundColor Yellow
docker compose -f docker-compose.prod.yml --env-file $EnvFile up -d --build
Write-Host "Done. Check: docker compose -f docker-compose.prod.yml --env-file $EnvFile ps" -ForegroundColor Green
Write-Host "Then open http://localhost (or your server IP)." -ForegroundColor Green
