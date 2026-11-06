# ============================================
# IVAP Restore Script - PowerShell
# Restore ไฟล์ sensitive จาก .backup/ กลับที่เดิม
# ============================================
# Usage: .\scripts\restore-env.ps1

$ROOT = Split-Path -Parent $PSScriptRoot
$BACKUP = Join-Path $ROOT ".backup"

Write-Host "=== IVAP Restore Script ===" -ForegroundColor Cyan
Write-Host "Restore from: $BACKUP" -ForegroundColor Gray
Write-Host ""

if (-not (Test-Path $BACKUP)) {
    Write-Host "ERROR: .backup/ folder not found!" -ForegroundColor Red
    Write-Host "Run backup-env.ps1 first." -ForegroundColor Red
    exit 1
}

# --- Restore ENV files ---
Write-Host "[ENV Files]" -ForegroundColor Yellow
$envFiles = @(
    @{ Src = "env\.env.prod";         Dst = ".env.prod" },
    @{ Src = "env\.env.local";        Dst = ".env.local" },
    @{ Src = "env\IVAP_SERVICE.env";  Dst = "IVAP_SERVICE\.env" }
)

foreach ($f in $envFiles) {
    $src = Join-Path $BACKUP $f.Src
    $dst = Join-Path $ROOT $f.Dst
    if (Test-Path $src) {
        Copy-Item $src $dst -Force
        Write-Host "  OK: $($f.Dst)" -ForegroundColor Green
    } else {
        Write-Host "  SKIP: $($f.Src) (not in backup)" -ForegroundColor DarkGray
    }
}

# --- Restore DB dump ---
Write-Host "`n[Database]" -ForegroundColor Yellow
$dbSrc = Join-Path $BACKUP "db\backup_data.sql"
if (Test-Path $dbSrc) {
    Copy-Item $dbSrc (Join-Path $ROOT "backup_data.sql") -Force
    Write-Host "  OK: backup_data.sql" -ForegroundColor Green
} else {
    Write-Host "  SKIP: backup_data.sql (not in backup)" -ForegroundColor DarkGray
}

Write-Host "`n=== Restore Complete ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "NOTE: Model weights (.pt) need to be copied manually from:" -ForegroundColor Yellow
Write-Host "  $BACKUP\models\" -ForegroundColor Gray
