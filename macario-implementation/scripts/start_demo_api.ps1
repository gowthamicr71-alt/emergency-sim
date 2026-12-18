# Start the demo API: Ryan's canonical engine, the city-wide fleet (or the 9-station fallback),
# and the Results page reading Gowthami's database.
#
#   powershell -ExecutionPolicy Bypass -File scripts\start_demo_api.ps1              # city-wide fleet
#   powershell -ExecutionPolicy Bypass -File scripts\start_demo_api.ps1 -Fleet baseline   # 9 stations, 18 units
#
# DATABASE_URL is read from your Windows user settings into this process only; it is never printed or saved.
param(
    [ValidateSet("city", "baseline")] [string] $Fleet = "city",
    [string] $Python = "C:\dispatch\.venv-macario\Scripts\python.exe",
    [string] $RyanRepo = "C:\dispatch\ryan-engine",
    [string] $GowthamiPython = "C:\dispatch\.venv-gowthami\Scripts\python.exe",
    [int] $Port = 8000
)
$ErrorActionPreference = "Stop"
# Make relative paths absolute now: the script changes folder before it starts Python.
foreach ($name in "Python", "RyanRepo", "GowthamiPython") {
    $value = Get-Variable -Name $name -ValueOnly
    if (Test-Path $value) { Set-Variable -Name $name -Value (Resolve-Path $value).Path }
}
$Backend = Join-Path $PSScriptRoot "..\backend" | Resolve-Path
$MapGraph = Join-Path $Backend "..\..\maps-cache\city\cache\graph.graphml"
if (-not (Test-Path $Python)) { throw "Python not found: $Python" }
if (-not (Test-Path (Join-Path $RyanRepo "core\strategies.py"))) { throw "Ryan's engine not found in $RyanRepo" }
if (-not (Test-Path $MapGraph)) { throw "City map cache missing ($MapGraph). The demo never downloads the map; copy maps-cache first." }

$env:ENGINE = "ryan"
$env:RYAN_REPO = $RyanRepo
$env:FLEET = $Fleet
$env:RESULTS_SOURCE = "gowthami"
$env:GOWTHAMI_BACKEND = (Join-Path $Backend "..\..\gowthami-implementation\backend" | Resolve-Path).Path
$env:GOWTHAMI_PYTHON = $GowthamiPython
$env:DATABASE_URL = [Environment]::GetEnvironmentVariable("DATABASE_URL", "User")
if (-not $env:DATABASE_URL) { Write-Warning "DATABASE_URL is not in your user settings: the Results page will show its empty state." }

Write-Host "Demo API: ENGINE=ryan FLEET=$Fleet RESULTS_SOURCE=gowthami RYAN_REPO=$RyanRepo port $Port"
Write-Host "First start loads the city graph (about 30-60 s). After 'Application startup complete', open http://localhost:5173/simulator (or http://localhost:5173 for the overview page)."
Set-Location $Backend
& $Python -B -m uvicorn app.main:app --host 127.0.0.1 --port $Port
