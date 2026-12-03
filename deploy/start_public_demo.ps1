# ECHO NLP Lab 2.0: zero-cost public demo from this PC (Docker + Cloudflare quick tunnel).
#
#   powershell -ExecutionPolicy Bypass -File E:\ECHO-research\kn-sentiment-v2\deploy\start_public_demo.ps1
#
# What it does (nothing is paid, no account or card is needed):
#   1. builds the hardened image deploy/Dockerfile (skip with -SkipBuild); API docs are disabled, no private data inside;
#   2. runs it locally on 127.0.0.1:18012 with a 3 GB memory cap (measured need: ~1.3 GB, peaks ~2 GB);
#   3. starts a Cloudflare *quick tunnel* and prints the public https://<random>.trycloudflare.com URL.
# Stop with Ctrl+C: the tunnel closes and the container is removed. The URL works only while this window is open and
# changes every time you start it. Cloudflare's terms describe quick tunnels as intended for testing/development.
param([switch]$SkipBuild, [int]$Port = 18012)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$cf = 'C:\Program Files (x86)\cloudflared\cloudflared.exe'
if (-not (Test-Path $cf)) { $cf = (Get-Command cloudflared -ErrorAction Stop).Source }
if (-not $SkipBuild) { docker build -f "$root\deploy\Dockerfile" -t echo-lab:research $root; if ($LASTEXITCODE) { throw 'docker build failed' } }
docker rm -f echo-public 2>$null | Out-Null
docker run -d --name echo-public --memory=3g -p "127.0.0.1:${Port}:10000" echo-lab:research | Out-Null
Write-Host 'Waiting for the models to load...'
for ($i = 0; $i -lt 120; $i++) {
    try { if ((Invoke-RestMethod "http://127.0.0.1:$Port/api/health" -TimeoutSec 5).status -eq 'ok') { break } } catch { }
    Start-Sleep -Seconds 1
}
Write-Host "Local: http://127.0.0.1:$Port/   Starting the public tunnel; look for the https://...trycloudflare.com line below."
Write-Host 'Share that URL. Press Ctrl+C to stop the demo.'
try { & $cf tunnel --no-autoupdate --url "http://127.0.0.1:$Port" }
finally { docker rm -f echo-public 2>$null | Out-Null; Write-Host 'Demo stopped; container removed.' }
