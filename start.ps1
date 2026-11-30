# ─────────────────────────────────────────────────────────────
# L3 Voice Ledger — One-command start script (PowerShell)
# Usage:
#   .\start.ps1           → lite profile (L3 dev server)
#   .\start.ps1 pro       → full stack (L1 + L2 + L3 via Docker)
#   .\start.ps1 dev       → local dev with npm
# ─────────────────────────────────────────────────────────────
param(
    [string]$Profile = "lite"
)

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$ErrorActionPreference = "Stop"

# Copy .env if missing
if (-not (Test-Path "$Root\.env")) {
    Copy-Item "$Root\.env.example" "$Root\.env"
    Write-Host "✅ Created .env from .env.example" -ForegroundColor Green
}

Write-Host "🚀 Starting L3 Voice Ledger [profile: $Profile]" -ForegroundColor Cyan

switch ($Profile) {
    "dev" {
        Set-Location "$Root\L3"
        if (-not (Test-Path "node_modules")) {
            Write-Host "📦 Installing L3 dependencies..." -ForegroundColor Yellow
            npm install
        }
        Write-Host "🌐 L3 dev server → http://localhost:3000" -ForegroundColor Green
        npm run dev
    }
    "pro" {
        Set-Location $Root
        docker compose --profile pro up --build -d
        Write-Host ""
        Write-Host "✅ All services started (pro profile):" -ForegroundColor Green
        Write-Host "   L1 (STT)  → http://localhost:8001/health"
        Write-Host "   L2 (LLM)  → http://localhost:8002/health"
        Write-Host "   L3 (PWA)  → http://localhost:3000"
    }
    default {
        # lite: just L3 dev
        Set-Location "$Root\L3"
        if (-not (Test-Path "node_modules")) {
            Write-Host "📦 Installing L3 dependencies..." -ForegroundColor Yellow
            npm install
        }
        Write-Host "🌐 L3 lite → http://localhost:3000" -ForegroundColor Green
        npm run dev
    }
}
