# Démonstration DÉCLIC : serveur et pages du même dossier, sur un port libre. N'arrête aucun autre programme.
#   .\Launch-Demo.ps1          démarre et ouvre le navigateur (Ctrl+C pour arrêter)
#   .\Launch-Demo.ps1 -Check   démarre, vérifie, arrête
param([string]$Python, [int]$Port = 8000, [switch]$Check, [string]$Database)
$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$candidates = @($Python, $env:DECLIC_PYTHON, (Join-Path $root '.venv\Scripts\python.exe'),
    (Join-Path $env:USERPROFILE 'Documents\Codex\2026-12-06\new-chat\implementation\.venv\Scripts\python.exe')) | Where-Object { $_ }
$py = $candidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
if (-not $py) { throw 'Python introuvable. Relancez avec -Python <chemin\python.exe>.' }
& $py -c "import fastapi, uvicorn, numpy, torch, pydantic"
if ($LASTEXITCODE -ne 0) { throw "Dépendances manquantes pour $py. Rien n'est installé automatiquement." }

$free = $null
foreach ($candidate in $Port..($Port + 20)) {
    if (-not (Get-NetTCPConnection -LocalPort $candidate -State Listen -ErrorAction SilentlyContinue)) { $free = $candidate; break }
}
if (-not $free) { throw "Aucun port libre entre $Port et $($Port + 20)." }
if ($free -ne $Port) { Write-Host "Port $Port occupé (laissé tel quel) ; utilisation du port $free." }

$env:PYTHONPATH = $root
if ($Database) { $env:DECLIC_LEARNING_DB = (Resolve-Path -LiteralPath $Database).Path }
$branch = & git -C $root rev-parse --abbrev-ref HEAD 2>$null
$commit = & git -C $root rev-parse --short HEAD 2>$null
Write-Host "DÉCLIC $branch $commit"
Write-Host "Dossier : $root"
Write-Host "Données : $(if ($env:DECLIC_LEARNING_DB) { $env:DECLIC_LEARNING_DB } else { Join-Path $root 'runtime\learning.sqlite' })"

$server = Start-Process -FilePath $py -ArgumentList '-X', 'utf8', '-B', '-m', 'uvicorn', 'axis7.server:app', '--host', '127.0.0.1', '--port', "$free" -WorkingDirectory $root -PassThru -NoNewWindow
try {
    $url = "http://127.0.0.1:$free"
    $ready = $false
    foreach ($attempt in 1..90) {
        if ($server.HasExited) { throw 'Le serveur s''est arrêté au démarrage : voir le message ci-dessus.' }
        try { Invoke-RestMethod "$url/api/learn/learners" -TimeoutSec 2 | Out-Null; $ready = $true; break } catch { Start-Sleep -Milliseconds 700 }
    }
    if (-not $ready) { throw "Le serveur ne répond pas sur $url." }
    $paths = (Invoke-RestMethod "$url/openapi.json" -TimeoutSec 10).paths.PSObject.Properties.Name
    if ($paths -notcontains '/api/learn/learners/{learner_id}/timeline') { throw 'Serveur et pages ne correspondent pas : route timeline absente.' }
    foreach ($page in 'aujourdhui', 'pratiquer', 'competences', 'progression', 'historique', 'profil', 'seance') {
        $status = (Invoke-WebRequest "$url/web/$page.html" -UseBasicParsing -TimeoutSec 10).StatusCode
        if ($status -ne 200) { throw "Page $page indisponible ($status)." }
    }
    Write-Host "PRÊT : $url/web/aujourdhui.html" -ForegroundColor Green
    if ($Check) { return }
    Start-Process "$url/web/aujourdhui.html"
    Wait-Process -Id $server.Id
}
finally {
    if (-not $server.HasExited) { Stop-Process -Id $server.Id -Force; Write-Host 'Serveur arrêté.' }
}
