<#
.SYNOPSIS
  Restore IVAP database from a PostgreSQL dump (e.g. backup_data.sql).

.DESCRIPTION
  - ลบบรรทัด \restrict และ \unrestrict ในไฟล์ backup (ไม่ใช่คำสั่งมาตรฐาน psql)
  - รองรับทั้ง Docker (container ivap_db) และการเชื่อมต่อตรง (localhost)

.PARAMETER BackupPath
  Path to the .sql backup file (e.g. C:\Users\...\Downloads\backup_data.sql).

.PARAMETER Docker
  If set, restore into the ivap_db container (docker compose must be running).

.PARAMETER NoDrop
  If set, do not DROP/CREATE database; restore into existing DB (may conflict if schema exists).

.EXAMPLE
  .\restore-db-from-backup.ps1 -BackupPath "$env:USERPROFILE\Downloads\backup_data.sql" -Docker

.NOTES
  หลัง restore ถ้า login ไม่ได้ (401): backup มีแค่ password hash ไม่มี plain password
  - ถ้ารันแอปด้วย Docker: รันรีเซ็ตรหัส *ใน container api* (ใช้ DB ตัวเดียวกับ API):
      docker compose -f docker-compose.yml exec api python -m scripts.reset_admin_password_after_restore --username admin --password Admin@123
  - ถ้ารัน API บนเครื่อง (ไม่ใช้ Docker): cd IVAP_SERVICE; python -m scripts.reset_admin_password_after_restore
  จากนั้น login ด้วย username=admin, password=Admin@123
#>
param(
    [Parameter(Mandatory = $true)]
    [string] $BackupPath,
    [switch] $Docker,
    [switch] $NoDrop
)

$ErrorActionPreference = "Stop"
# Project root = parent of scripts folder (e.g. IVAP_PROJECT)
$ProjectRoot = Split-Path $PSScriptRoot -Parent
if (-not (Test-Path $ProjectRoot)) { $ProjectRoot = (Get-Location).Path }

# Load DB_* from .env.local (or keep env vars if already set)
$EnvFile = Join-Path $ProjectRoot ".env.local"
$DbUser = $env:DB_USER
$DbName = $env:DB_NAME
$script:DbPassword = $env:DB_PASSWORD
if (-not $DbUser) { $DbUser = "ivap_user" }
if (-not $DbName) { $DbName = "ivap_dev" }
if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        if ($_ -match '^\s*DB_USER\s*=\s*(.+)$') { $DbUser = $Matches[1].Trim() }
        if ($_ -match '^\s*DB_NAME\s*=\s*(.+)$') { $DbName = $Matches[1].Trim() }
        if ($_ -match '^\s*DB_PASSWORD\s*=\s*(.+)$') { $script:DbPassword = $Matches[1].Trim() }
    }
}
# รหัสที่ใช้ตั้งใน PostgreSQL ต้องเป็นค่า decode แล้ว (API/asyncpg decode %40 เป็น @ จาก URL)
try { $script:DbPasswordForPg = [uri]::UnescapeDataString($script:DbPassword) } catch { $script:DbPasswordForPg = $script:DbPassword }

if (-not (Test-Path $BackupPath)) {
    Write-Error "Backup file not found: $BackupPath"
}

# Strip lines that cause "unrecognized command" in psql (\restrict, \unrestrict)
$TempSql = [System.IO.Path]::GetTempFileName()
$reader = [System.IO.File]::OpenText($BackupPath)
$writer = [System.IO.StreamWriter]::new($TempSql)
try {
    while ($null -ne ($line = $reader.ReadLine())) {
        if ($line -notmatch '^\s*\\restrict\s' -and $line -notmatch '^\s*\\unrestrict\s') {
            $writer.WriteLine($line)
        }
    }
} finally {
    $reader.Close()
    $writer.Close()
}

try {
    if ($Docker) {
        $container = "ivap_db"
        $running = docker ps --filter "name=$container" --format "{{.Names}}" 2>$null
        if ($running -ne $container) {
            Write-Error "Container '$container' is not running. Start stack first: docker compose -f docker-compose.prod.yml --env-file .env.local up -d"
        }
        # ใน Docker: ถ้า volume เก่ามีแค่ postgres จะใช้ postgres สร้าง role ตาม .env; ถ้ามีแค่ ivap_user ใช้ DbUser ตรงๆ
        $dropSql = 'DROP DATABASE IF EXISTS "' + $DbName + '";'
        $createDbSql = 'CREATE DATABASE "' + $DbName + '" OWNER ' + $DbUser + ';'
        $escapedPassword = ($script:DbPasswordForPg -replace "'", "''")
        $usePostgres = $false
        docker exec -e PGPASSWORD=$script:DbPassword $container psql -U postgres -d postgres -c "SELECT 1" 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $usePostgres = $true }

        if (-not $NoDrop) {
            Write-Host "Recreating database '$DbName'..."
            if ($usePostgres) {
                Write-Host "Ensuring role '$DbUser' exists..."
                $doBlock = "DO `$`$ BEGIN CREATE ROLE $DbUser WITH LOGIN PASSWORD '$escapedPassword'; EXCEPTION WHEN duplicate_object THEN NULL; END `$`$;"
                docker exec -e PGPASSWORD=$script:DbPassword $container psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c $doBlock
                docker exec -e PGPASSWORD=$script:DbPassword $container psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c $dropSql
                docker exec -e PGPASSWORD=$script:DbPassword $container psql -U postgres -d postgres -v ON_ERROR_STOP=1 -c $createDbSql
            } else {
                docker exec -e PGPASSWORD=$script:DbPassword $container psql -U $DbUser -d postgres -v ON_ERROR_STOP=1 -c $dropSql
                docker exec -e PGPASSWORD=$script:DbPassword $container psql -U $DbUser -d postgres -v ON_ERROR_STOP=1 -c $createDbSql
            }
        }
        $restoreUser = if ($usePostgres) { "postgres" } else { $DbUser }
        Write-Host "Restoring from backup (this may take a minute)..."
        Get-Content $TempSql -Raw | docker exec -e PGPASSWORD=$script:DbPassword -i $container psql -U $restoreUser -d $DbName -v ON_ERROR_STOP=1
    } else {
        $port = 5433
        if (-not $script:DbPassword) { Write-Error "Set DB_PASSWORD in .env.local or environment." }
        if (-not $NoDrop) {
            Write-Host "Dropping and recreating database '$DbName' (port $port)..."
            $env:PGPASSWORD = $script:DbPassword
            $dropSql = 'DROP DATABASE IF EXISTS "' + $DbName + '";'
            $createDbSql = 'CREATE DATABASE "' + $DbName + '" OWNER ' + $DbUser + ';'
            psql -h localhost -p $port -U $DbUser -d postgres -v ON_ERROR_STOP=1 -c $dropSql
            psql -h localhost -p $port -U $DbUser -d postgres -v ON_ERROR_STOP=1 -c $createDbSql
        }
        Write-Host "Restoring from backup..."
        $env:PGPASSWORD = $script:DbPassword
        Get-Content $TempSql -Raw | psql -h localhost -p $port -U $DbUser -d $DbName -v ON_ERROR_STOP=1
    }
    Write-Host "Restore completed."
} finally {
    Remove-Item $TempSql -Force -ErrorAction SilentlyContinue
}
