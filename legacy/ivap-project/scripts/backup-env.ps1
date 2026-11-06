# ============================================
# IVAP Backup Script - PowerShell
# Backup ไฟล์ sensitive ไว้ใน .backup/
# ============================================
# Usage: .\scripts\backup-env.ps1

$ROOT = Split-Path -Parent $PSScriptRoot
$BACKUP = Join-Path $ROOT ".backup"
$TIMESTAMP = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"

Write-Host "=== IVAP Backup Script ===" -ForegroundColor Cyan
Write-Host "Backup to: $BACKUP" -ForegroundColor Gray
Write-Host ""

# สร้าง folder
New-Item -ItemType Directory -Path "$BACKUP\env" -Force | Out-Null
New-Item -ItemType Directory -Path "$BACKUP\db" -Force | Out-Null
New-Item -ItemType Directory -Path "$BACKUP\models" -Force | Out-Null

# --- Backup ENV files ---
Write-Host "[ENV Files]" -ForegroundColor Yellow
$envFiles = @(
    @{ Src = ".env.prod";          Dst = "env\.env.prod" },
    @{ Src = ".env.local";         Dst = "env\.env.local" },
    @{ Src = "IVAP_SERVICE\.env";  Dst = "env\IVAP_SERVICE.env" }
)

foreach ($f in $envFiles) {
    $src = Join-Path $ROOT $f.Src
    $dst = Join-Path $BACKUP $f.Dst
    if (Test-Path $src) {
        Copy-Item $src $dst -Force
        Write-Host "  OK: $($f.Src)" -ForegroundColor Green
    } else {
        Write-Host "  SKIP: $($f.Src) (not found)" -ForegroundColor DarkGray
    }
}

# --- Backup DB dump ---
Write-Host "`n[Database]" -ForegroundColor Yellow
$dbFile = Join-Path $ROOT "backup_data.sql"
if (Test-Path $dbFile) {
    Copy-Item $dbFile "$BACKUP\db\backup_data.sql" -Force
    Write-Host "  OK: backup_data.sql" -ForegroundColor Green
} else {
    Write-Host "  SKIP: backup_data.sql (not found)" -ForegroundColor DarkGray
}

# --- Backup Model Weights (.pt files) ---
Write-Host "`n[Model Weights]" -ForegroundColor Yellow
$ptFiles = Get-ChildItem -Path $ROOT -Filter "*.pt" -Recurse -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notlike "*\.backup*" -and $_.FullName -notlike "*node_modules*" }

if ($ptFiles.Count -gt 0) {
    foreach ($pt in $ptFiles) {
        $relPath = $pt.FullName.Substring($ROOT.Length + 1).Replace("\", "_")
        Copy-Item $pt.FullName "$BACKUP\models\$relPath" -Force
        Write-Host "  OK: $($pt.FullName.Substring($ROOT.Length + 1))" -ForegroundColor Green
    }
} else {
    Write-Host "  SKIP: No .pt files found" -ForegroundColor DarkGray
}

Write-Host "`n=== Backup Complete ===" -ForegroundColor Cyan
Write-Host "Location: $BACKUP" -ForegroundColor Gray
