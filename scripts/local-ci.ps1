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
    try {
        $global:LASTEXITCODE = 0
        & $block
        if ($null -ne $LASTEXITCODE -and $LASTEXITCODE -ne 0) {
            throw "exit code $LASTEXITCODE"
        }
        Write-Host "PASS  $name ($([int]$sw.Elapsed.TotalSeconds)s)" -ForegroundColor Green
    }
    catch {
        $script:failed++
        Write-Host "FAIL  $name — $_" -ForegroundColor Red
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
        # conftest uses in-memory SQLite + FakeRedis; leave DATABASE_URL/REDIS unset unless caller set them.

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
        Invoke-Gate "docker compose config" {
            docker compose -f docker-compose.yml config --quiet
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
