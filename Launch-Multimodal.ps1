param([int]$Port=8793,[switch]$Open)
$ErrorActionPreference='Stop'
$repo=$PSScriptRoot
$venv=Join-Path (Split-Path $repo -Parent) '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venv)) { throw 'Create the isolated environment described in docs/MULTIMODAL_RUNBOOK.md first.' }
$env:OMP_NUM_THREADS='2'; $env:MKL_NUM_THREADS='2'; $env:PYTHONUTF8='1'
$env:NUMBA_CACHE_DIR=Join-Path (Split-Path $repo -Parent) 'numba-cache'
$source=Join-Path (Split-Path (Split-Path $repo -Parent) -Parent) 'integration-feasibility\omr-original'
if (Test-Path -LiteralPath $source) {$env:DECLIC_OMR_ROOT=$source}
$occupied=Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
if ($occupied) { throw "Port $Port is occupied. Choose another port; no existing server will be stopped." }
Set-Location -LiteralPath $repo
Write-Host "DÉCLIC isolated academic laboratory: http://127.0.0.1:$Port/web/multimodal.html"
if ($Open) { Start-Process "http://127.0.0.1:$Port/web/multimodal.html" }
& $venv -B -m uvicorn axis7.server:app --host 127.0.0.1 --port $Port
