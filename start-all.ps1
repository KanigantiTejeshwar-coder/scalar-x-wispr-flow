<#
.SYNOPSIS
  Launch L1 (Speech), L2 (Voice Khata Brain), and L3 (React PWA) together locally without Docker.
.EXAMPLE
  .\start-all.ps1
  .\start-all.ps1 -L1Mode pro
#>
param(
    [ValidateSet("mock", "lite", "pro")]
    [string]$L1Mode = "pro",
    [ValidateSet("lite", "pro")]
    [string]$L2Mode = "lite"
)

$ErrorActionPreference = "Stop"
$Workspace = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonExe = Join-Path $Workspace "services\L1-speech\.venv\Scripts\python.exe"
$L1Dir = Join-Path $Workspace "scalar-x-wispr-flow-main\scalar-x-wispr-flow-main\L1"
$L2Dir = Join-Path $Workspace "scalar-x-wispr-flow-main\scalar-x-wispr-flow-main\L2"
$L3Dir = Join-Path $Workspace "scalar-x-wispr-flow-main\scalar-x-wispr-flow-main"

if (-not (Test-Path $PythonExe)) {
    throw "Python venv not found at $PythonExe"
}

Write-Host "Starting L1 (Speech, mode=$L1Mode) on :8001..." -ForegroundColor Cyan
$env:L1_RUN_MODE = $L1Mode
$l1Proc = Start-Process -FilePath $PythonExe `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001" `
    -WorkingDirectory $L1Dir `
    -PassThru

Write-Host "Starting L2 (Voice Khata Brain, mode=$L2Mode) on :8002..." -ForegroundColor Cyan
$env:L2_MODE = $L2Mode
$env:PORT = "8002"
$l2Proc = Start-Process -FilePath $PythonExe `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002" `
    -WorkingDirectory $L2Dir `
    -PassThru

Write-Host "Waiting for L1 and L2 health checks (GPU model load may take ~60-120s)..." -ForegroundColor Yellow
$l1Ok = $false; $l2Ok = $false
for ($i = 0; $i -lt 120; $i++) {
    Start-Sleep -Seconds 1
    if (-not $l1Ok) { try { $null = Invoke-RestMethod "http://localhost:8001/health" -TimeoutSec 2; $l1Ok = $true } catch {} }
    if (-not $l2Ok) { try { $null = Invoke-RestMethod "http://localhost:8002/health" -TimeoutSec 2; $l2Ok = $true } catch {} }
    if ($l1Ok -and $l2Ok) { break }
}
if (-not $l1Ok) { Write-Warning "L1 (:8001) did not respond yet - check its console window." }
if (-not $l2Ok) { Write-Warning "L2 (:8002) did not respond yet - check its console window." }

Write-Host "Starting L3 (React PWA) on :3000..." -ForegroundColor Green
Write-Host "  L1 -> http://localhost:8001/health"
Write-Host "  L2 -> http://localhost:8002/health"
Write-Host "  L3 -> http://localhost:3000"
Write-Host "Press Ctrl+C to stop L3 (and clean up L1/L2)." -ForegroundColor Yellow

try {
    Push-Location $L3Dir
    npm run dev
} finally {
    Pop-Location
    if ($l1Proc -and -not $l1Proc.HasExited) { Stop-Process -Id $l1Proc.Id -Force }
    if ($l2Proc -and -not $l2Proc.HasExited) { Stop-Process -Id $l2Proc.Id -Force }
}
