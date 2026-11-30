#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
# L3 Voice Ledger — One-command start script
# Usage:
#   ./start.sh           → lite profile (L3 dev server only)
#   ./start.sh pro       → full stack (L1 + L2 + L3)
#   ./start.sh dev       → local dev (npm run dev in L3)
# ─────────────────────────────────────────────────────────────
set -e

PROFILE="${1:-lite}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Copy .env if missing
if [ ! -f "$ROOT_DIR/.env" ]; then
  cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
  echo "✅ Created .env from .env.example"
fi

echo "🚀 Starting L3 Voice Ledger [profile: $PROFILE]"

if [ "$PROFILE" = "dev" ]; then
  cd "$ROOT_DIR/L3"
  if [ ! -d node_modules ]; then
    echo "📦 Installing L3 dependencies..."
    npm install
  fi
  echo "🌐 L3 dev server → http://localhost:3000"
  npm run dev
elif [ "$PROFILE" = "pro" ]; then
  docker compose --profile pro up --build -d
  echo ""
  echo "✅ All services started (pro profile):"
  echo "   L1 (STT)  → http://localhost:${L1_PORT:-8001}/health"
  echo "   L2 (LLM)  → http://localhost:${L2_PORT:-8002}/health"
  echo "   L3 (PWA)  → http://localhost:${L3_PORT:-3000}"
else
  # lite: just L3
  cd "$ROOT_DIR/L3"
  if [ ! -d node_modules ]; then
    echo "📦 Installing L3 dependencies..."
    npm install
  fi
  echo "🌐 L3 lite → http://localhost:3000"
  npm run dev
fi
