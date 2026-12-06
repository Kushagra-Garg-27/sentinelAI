<#
.SYNOPSIS
    Safe local startup helper for the SentinelAI academic demonstration stack.
.DESCRIPTION
    Verifies backend/.env, PostgreSQL container/service readiness, Alembic schema state,
    Ollama + qwen3:4b model availability, optional LLM prewarm, and starts Uvicorn + Vite.
    Does not create or delete PostgreSQL volumes or erase existing data.
#>
param(
    [switch]$Warm,
    [switch]$SkipSeed,
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$PythonExe = Join-Path $BackendDir "venv\Scripts\python.exe"

Write-Host "=== SentinelAI Local Demo Startup ===" -ForegroundColor Cyan

# 1. Check backend/.env
$EnvFile = Join-Path $BackendDir ".env"
if (-not (Test-Path $EnvFile)) {
    Write-Error "Missing $EnvFile. Copy backend\.env.example to backend\.env and configure database/auth values before starting."
}
Write-Host "[OK] backend/.env present" -ForegroundColor Green

# 2. Check Python venv
if (-not (Test-Path $PythonExe)) {
    Write-Error "Missing backend virtualenv at $PythonExe."
}

# 3. Check PostgreSQL (start existing compose service if docker is available)
try {
    docker info *> $null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[INFO] Ensuring PostgreSQL container is up..." -ForegroundColor Gray
        Push-Location $RepoRoot
        docker compose up -d --wait postgres
        Pop-Location
    }
} catch {
    Write-Host "[WARN] Docker CLI unavailable; assuming local PostgreSQL is already running on localhost:5432." -ForegroundColor Yellow
}

# 4. Check Ollama & qwen3:4b
$OllamaUrl = "http://localhost:11434"
$ModelName = "qwen3:4b"
$OllamaReady = $false
try {
    $tags = Invoke-RestMethod -Uri "$OllamaUrl/api/tags" -TimeoutSec 3
    $models = @($tags.models | ForEach-Object { $_.name })
    if ($models -contains $ModelName -or ($models | Where-Object { $_ -like "$ModelName*" }).Count -gt 0) {
        Write-Host "[OK] Ollama reachable with $ModelName loaded in registry" -ForegroundColor Green
        $OllamaReady = $true
    } else {
        Write-Host "[WARN] Ollama reachable, but $ModelName not found. Heuristic fallback will be used until pulled." -ForegroundColor Yellow
    }
} catch {
    Write-Host "[WARN] Ollama not reachable at $OllamaUrl. Heuristic fallback mode will apply." -ForegroundColor Yellow
}

if ($Warm -and $OllamaReady) {
    Write-Host "[INFO] Prewarming $ModelName on Ollama..." -ForegroundColor Gray
    $warmBody = @{
        model = $ModelName
        prompt = "OK"
        stream = $false
        think = $false
        keep_alive = "30m"
        options = @{ num_predict = 1; temperature = 0 }
    } | ConvertTo-Json -Depth 4
    Invoke-RestMethod -Uri "$OllamaUrl/api/generate" -Method Post -ContentType "application/json" -Body $warmBody -TimeoutSec 60 | Out-Null
    Write-Host "[OK] $ModelName prewarmed (keep_alive=30m)" -ForegroundColor Green
}

# 5. Alembic migrations & preflight check
Push-Location $BackendDir
& $PythonExe -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "alembic upgrade head failed." }

$preflightArgs = @("-m", "sentinel.scripts.preflight")
if (-not $SkipSeed) {
    $preflightArgs += "--seed-demo"
}
& $PythonExe @preflightArgs
if ($LASTEXITCODE -ne 0) {
    Write-Host "[WARN] Preflight returned non-zero status; inspect output above." -ForegroundColor Yellow
}
Pop-Location

if ($CheckOnly) {
    Write-Host "[DONE] Check-only mode complete." -ForegroundColor Cyan
    exit 0
}

# 6. Check if ports 8000 / 5173 are already listening
$BackendListening = (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue).Count -gt 0
$FrontendListening = (Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue).Count -gt 0

if ($BackendListening) {
    Write-Host "[OK] Backend already listening on http://127.0.0.1:8000" -ForegroundColor Green
} else {
    Write-Host "[INFO] Starting FastAPI backend on http://127.0.0.1:8000..." -ForegroundColor Gray
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$BackendDir'; .\venv\Scripts\python.exe -m uvicorn sentinel.main:app --host 127.0.0.1 --port 8000"
}

if ($FrontendListening) {
    Write-Host "[OK] Frontend already listening on http://localhost:5173" -ForegroundColor Green
} else {
    Write-Host "[INFO] Starting Vite frontend on http://localhost:5173..." -ForegroundColor Gray
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$FrontendDir'; npm run dev -- --host 127.0.0.1 --port 5173"
}

Write-Host ""
Write-Host "SentinelAI URLs:" -ForegroundColor Cyan
Write-Host "  Application : http://localhost:5173"
Write-Host "  Backend API : http://127.0.0.1:8000/health/ready"
Write-Host ""
Write-Host "Stop safely:" -ForegroundColor Cyan
Write-Host "  Close the launched Uvicorn/Vite PowerShell windows (or Ctrl+C in each)."
Write-Host "  Keep Postgres volume intact, or run 'docker compose stop postgres' when done."
