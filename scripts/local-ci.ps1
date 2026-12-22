# Local CI substitute — mirrors important GitHub Actions gates when Actions are skipped (billing).
#
# Usage (repo root):
#   .\scripts\local-ci.ps1
#   .\scripts\local-ci.ps1 -SkipFrontend
#   .\scripts\local-ci.ps1 -SkipBackend
#   .\scripts\local-ci.ps1 -SkipHelm
#   .\scripts\local-ci.ps1 -ComposeConfig
#   .\scripts\local-ci.ps1 -Quick   # skip mypy + frontend build (faster smoke)
#
# Exit non-zero on any failed gate. Skipped optional tools (helm missing) print WARN and continue.

param(
    [switch]$SkipBackend,
    [switch]$SkipFrontend,
    [switch]$SkipHelm,
    [switch]$ComposeConfig,
    [switch]$Quick,
    [switch]$SkipNpmCi
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$failed = 0
$started = Get-Date

function Write-Step([string]$name) {
    Write-Host ""
    Write-Host "=== $name ===" -ForegroundColor Cyan
}

function Invoke-Gate([string]$name, [scriptblock]$block) {
    Write-Step $name
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    # Native tools (pytest/ruff/npm) write warnings to stderr; with Stop that
    # becomes a terminating error even when exit code is 0 — only trust LASTEXITCODE.
    $prevEa = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $global:LASTEXITCODE = 0
        & $block
        if ($null -ne $LASTEXITCODE -and $LASTEXITCODE -ne 0) {
            $script:failed++
            Write-Host "FAIL  $name — exit code $LASTEXITCODE" -ForegroundColor Red
            return
        }
        Write-Host "PASS  $name ($([int]$sw.Elapsed.TotalSeconds)s)" -ForegroundColor Green
    }
    catch {
        $script:failed++
        Write-Host "FAIL  $name — $_" -ForegroundColor Red
    }
    finally {
        $ErrorActionPreference = $prevEa
    }
}

function Resolve-Python {
    $venvPy = Join-Path $repoRoot "backend\.venv\Scripts\python.exe"
    if (Test-Path $venvPy) { return $venvPy }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    throw "Python not found. Create backend\.venv or install Python 3.12+."
}

Write-Host "IVAP local-ci"
Write-Host "  Repo: $repoRoot"
Write-Host "  Time: $(Get-Date -Format o)"
Write-Host ""

# ── Backend ──────────────────────────────────────────────────────────
if (-not $SkipBackend) {
    $py = Resolve-Python
    Write-Host "Python: $py"

    $backend = Join-Path $repoRoot "backend"
    Push-Location $backend
    try {
        # Ensure ruff/mypy/pytest available (dev tools)
        & $py -c "import ruff, mypy, pytest" 2>$null
        if ($LASTEXITCODE -ne 0) {
            Write-Host "Installing backend requirements + requirements-dev.txt ..."
            & $py -m pip install -q -r requirements.txt -r requirements-dev.txt pytest-cov
            if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
        }

        Invoke-Gate "backend ruff check" { & $py -m ruff check . }
        Invoke-Gate "backend ruff format --check" { & $py -m ruff format --check . }
        if (-not $Quick) {
            Invoke-Gate "backend mypy" { & $py -m mypy }
        }
        else {
            Write-Host "SKIP  backend mypy (-Quick)" -ForegroundColor Yellow
        }
        Invoke-Gate "check_tenant_company_id" {
            & $py scripts/check_tenant_company_id.py
        }

        $tmp = Join-Path $env:TEMP "ivap-local-ci"
        foreach ($d in @("snapshots", "clips", "playground", "floor_plans", "camera_streams", "model_artifacts", "models_store", "datasets")) {
            New-Item -ItemType Directory -Force -Path (Join-Path $tmp $d) | Out-Null
        }
        # Settings() requires these at import; conftest still uses SQLite + FakeRedis.
        if (-not $env:DATABASE_URL) {
            $env:DATABASE_URL = "postgresql+asyncpg://test_user:test_pass@localhost:5432/test_db"
        }
        if (-not $env:REDIS_URL) { $env:REDIS_URL = "redis://localhost:6379/0" }
        if (-not $env:RATELIMIT_STORAGE_URI) { $env:RATELIMIT_STORAGE_URI = "redis://localhost:6379/0" }
        $env:SECRET_KEY = if ($env:SECRET_KEY) { $env:SECRET_KEY } else { "test-secret-key" }
        $env:APP_NAME = if ($env:APP_NAME) { $env:APP_NAME } else { "AI Vision Local CI" }
        $env:SNAPSHOTS_DIR = Join-Path $tmp "snapshots"
        $env:CLIPS_DIR = Join-Path $tmp "clips"
        $env:PLAYGROUND_DIR = Join-Path $tmp "playground"
        $env:FLOOR_PLAN_DIR = Join-Path $tmp "floor_plans"
        $env:CAMERA_STREAMS_DIR = Join-Path $tmp "camera_streams"
        $env:MODEL_ARTIFACTS_DIR = Join-Path $tmp "model_artifacts"
        $env:MODELS_DIR = Join-Path $tmp "models_store"
        $env:DATASETS_DIR = Join-Path $tmp "datasets"

        Invoke-Gate "backend pytest (not contract)" {
            & $py -m pytest tests/ -m "not contract" --tb=short `
                --cov=app --cov-report=term-missing --cov-fail-under=55
        }
    }
    finally {
        Pop-Location
    }
}
else {
    Write-Host "SKIP  backend (-SkipBackend)" -ForegroundColor Yellow
}

# ── Frontend ─────────────────────────────────────────────────────────
if (-not $SkipFrontend) {
    $frontend = Join-Path $repoRoot "frontend"
    Push-Location $frontend
    try {
        if (-not (Test-Path "node_modules")) {
            Invoke-Gate "frontend npm ci" { npm ci --legacy-peer-deps }
        }
        elseif (-not $SkipNpmCi) {
            # Only re-ci when lockfile newer than node_modules stamp (cheap heuristic)
            $lock = Get-Item "package-lock.json"
            $nm = Get-Item "node_modules"
            if ($lock.LastWriteTimeUtc -gt $nm.LastWriteTimeUtc) {
                Invoke-Gate "frontend npm ci (lockfile newer)" { npm ci --legacy-peer-deps }
            }
            else {
                Write-Host "OK    frontend node_modules present (-SkipNpmCi to silence)" -ForegroundColor DarkGray
            }
        }

        Invoke-Gate "frontend i18n:check" { npm run i18n:check }
        Invoke-Gate "frontend nx lint" { npx nx run frontend:lint }
        Invoke-Gate "frontend nx test" { npx nx run frontend:test --watch=false --coverage }
        if (-not $Quick) {
            Invoke-Gate "frontend nx build production" {
                npx nx run frontend:build --configuration=production
            }
        }
        else {
            Write-Host "SKIP  frontend build (-Quick)" -ForegroundColor Yellow
        }
    }
    finally {
        Pop-Location
    }
}
else {
    Write-Host "SKIP  frontend (-SkipFrontend)" -ForegroundColor Yellow
}

# ── Helm (optional) ──────────────────────────────────────────────────
if (-not $SkipHelm) {
    $helm = Get-Command helm -ErrorAction SilentlyContinue
    if ($helm) {
        Invoke-Gate "helm lint" { helm lint deploy/helm/ivap }
        Invoke-Gate "helm template" { helm template ivap deploy/helm/ivap | Out-Null }
    }
    else {
        Write-Host "SKIP  helm (not installed)" -ForegroundColor Yellow
    }
}
else {
    Write-Host "SKIP  helm (-SkipHelm)" -ForegroundColor Yellow
}

# ── docker compose config (optional) ────────────────────────────────
if ($ComposeConfig) {
    $docker = Get-Command docker -ErrorAction SilentlyContinue
    if ($docker) {
        $envPath = Join-Path $repoRoot "backend\.env"
        $stubbedEnv = $false
        if (-not (Test-Path $envPath)) {
            # compose env_file must exist; stub only for config validation
            New-Item -ItemType File -Path $envPath -Force | Out-Null
            $stubbedEnv = $true
            Write-Host "NOTE  created empty backend/.env stub for compose config" -ForegroundColor DarkGray
        }
        try {
            Invoke-Gate "docker compose config" {
                docker compose -f docker-compose.yml config --quiet
            }
        }
        finally {
            if ($stubbedEnv -and (Test-Path $envPath) -and ((Get-Item $envPath).Length -eq 0)) {
                Remove-Item $envPath -Force
            }
        }
    }
    else {
        Write-Host "SKIP  docker compose config (docker not found)" -ForegroundColor Yellow
    }
}

$elapsed = [int]((Get-Date) - $started).TotalSeconds
Write-Host ""
if ($failed -gt 0) {
    Write-Host "local-ci FAILED ($failed gate(s)) in ${elapsed}s" -ForegroundColor Red
    exit 1
}
Write-Host "local-ci PASSED in ${elapsed}s" -ForegroundColor Green
exit 0
