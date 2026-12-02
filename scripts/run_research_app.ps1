# ECHO research build (Sentiment v1 + opt-in v2) on http://127.0.0.1:8010
# Builds the React app and serves it together with the API from the research worktree.
# It never touches E:\ECHO's production server (port 8000).
#
#   powershell -ExecutionPolicy Bypass -File E:\ECHO-research\kn-sentiment-v2\scripts\run_research_app.ps1
#   powershell -ExecutionPolicy Bypass -File E:\ECHO-research\kn-sentiment-v2\scripts\run_research_app.ps1 -SkipBuild -Port 8011
param([int]$Port = 8010, [switch]$SkipBuild)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = 'E:\ECHO\.venv\Scripts\python.exe'   # existing environment; only read, never modified
if (-not $SkipBuild) {
    Push-Location (Join-Path $root 'frontend')
    if (-not (Test-Path node_modules)) { npm ci --no-audit --no-fund }
    npm run build
    Pop-Location
}
Write-Host "ECHO research build: http://127.0.0.1:$Port/lab/sentiment?gen=v2   (Ctrl+C to stop)"
& $python -m uvicorn app.main:app --app-dir (Join-Path $root 'backend') --host 127.0.0.1 --port $Port
