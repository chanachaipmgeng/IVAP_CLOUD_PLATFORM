$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$useSlim = $env:IVAP_DOCKER_SLIM -eq "1"
$composeFiles = @("-f", "docker-compose.yml", "-f", "docker-compose.api-dev.yml")
if ($useSlim) {
    $composeFiles = @("-f", "docker-compose.yml", "-f", "docker-compose.slim.yml", "-f", "docker-compose.api-dev.yml")
}

if ($args -contains "-Build") {
    Write-Host "Building api image (หลังแก้ pyproject / Dockerfile / requirements)..." -ForegroundColor Cyan
    docker compose @composeFiles build api
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "Starting api without rebuild — โค้ดใน IVAP_SERVICE จะถูก mount และ reload อัตโนมัติ" -ForegroundColor Green
docker compose @composeFiles up -d api --no-build
if ($LASTEXITCODE -ne 0) {
    Write-Host "ยังไม่มี image หรือ compose ล้มเหลว — รันครั้งแรกด้วย: $($MyInvocation.MyCommand.Name) -Build" -ForegroundColor Yellow
    exit $LASTEXITCODE
}
