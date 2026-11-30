# L3 Voice Ledger

> Mobile-first installable PWA — speak your expenses, get AI replies, track everything offline.

## Architecture

```
Browser (PWA)
    │
    ├── L1: Speech-to-Text  (FastAPI + Whisper)  → :8001
    ├── L2: LLM Processor   (FastAPI + Ollama)   → :8002
    └── L3: React PWA       (Vite)               → :3000
```

## Quick Start (No Keys Needed)

### Option 1 — Local Dev (Fastest)

```bash
# Windows (PowerShell)
.\start.ps1

# macOS / Linux
chmod +x start.sh && ./start.sh
```

Open **http://localhost:3000** — works immediately with zero config.

> **No API keys needed.** L3 uses your browser's built-in speech recognition and
> echo mode for LLM. Set keys in `.env` to unlock full features.

### Option 2 — Full Stack (Docker)

```bash
# Lite profile (L3 only via Docker):
docker compose --profile lite up

# Pro profile (L1 + L2 + L3):
docker compose --profile pro up --build
```

## Setup Steps

### 1. Prerequisites

| Tool | Version | Required |
|------|---------|---------|
| Node.js | 20+ | Yes (for `dev` / `lite`) |
| npm | 10+ | Yes |
| Docker + Compose | 24+ | Only for `pro` profile |
| Python | 3.11+ | Only for running L1/L2 locally |

### 2. Environment Setup

```bash
cp .env.example .env
# Edit .env with your preferred editor
```

### 3. Key-by-Key Feature Table

| Feature | Required Key | Fallback when missing |
|---------|-------------|----------------------|
| Speech-to-Text | `VITE_L1_URL` (pointing to L1) | Browser `SpeechRecognition` API |
| LLM Replies | `VITE_L2_URL` (pointing to L2) | Echo mode (`[Offline] You said: …`) |
| OpenAI GPT-4o-mini | `OPENAI_API_KEY` | Local Ollama → echo |
| PWA install | None | Always available |
| Offline queue | None | Always available (IndexedDB) |

### 4. Running L1 Locally (Optional)

```bash
cd L1
pip install -r requirements.txt
uvicorn main:app --port 8001
```

Then leave `VITE_L1_URL` blank (to use Vite's `/api/l1` proxy) or set `VITE_L1_URL=http://localhost:8001` in `.env`.

### 5. Running L2 Locally (Optional)

```bash
cd L2
pip install -r requirements.txt
uvicorn main:app --port 8002
```

Then leave `VITE_L2_URL` blank (to use Vite's `/api/l2` proxy) or set `VITE_L2_URL=http://localhost:8002` in `.env`.

L2 runs in **Lite mode** out of the box (rule-based Hinglish/English khata NLU + SQLite ledger with zero API keys). To enable **Pro mode** LLM extraction, set `L2_MODE=pro` and `LLM_API_KEY` (or `OPENAI_API_KEY`) in `.env`.

## Features

### 🎙️ Voice Input
- Large tap-to-speak mic button
- Client-side Voice Activity Detection (VAD) — auto-stops on silence
- Audio resampled to **16 kHz mono** WAV before sending to L1
- Live interim transcript while speaking

### 🤖 AI Processing
- Sends transcript to L2 for natural language understanding
- Extracts transaction data (amount, category, direction)
- Confirmation UI for destructive actions

### 📒 Ledger View
- All interactions stored locally
- Tap **Ledger** to review history
- Timestamps + input/output pairs

### ⌨️ Typed Fallback
- Full text input when voice isn't available
- Press Enter or click Send

### 🌐 Low-Bandwidth Mode
- Disables audio I/O, uses browser STT + text-only output
- Toggle via the banner at top of screen

### 📶 Offline Support
- Works fully offline with echo mode
- Failed requests queued in IndexedDB
- Auto-syncs when connection restored
- Visible offline/queue badge in header

### 📲 PWA / Installable
- Add to home screen on iOS/Android
- Works in standalone mode
- Service worker caches all assets

## Running Tests

### L2 Brain Unit Tests & Accuracy Benchmark

```bash
cd L2
python -m unittest discover -s tests -v
python scripts/benchmark_accuracy.py
```

### L3 Frontend Build & Unit Tests

```bash
npm install
npm test
npm run build
```

## Docker Profiles

| Profile | Services | Use case |
|---------|----------|---------|
| `lite` | L3 only | Demo, frontend dev |
| `pro` | L1 + L2 + L3 | Full production stack |

```bash
docker compose --profile lite up     # just the PWA
docker compose --profile pro up      # full stack
```

## Project Structure

```text
├── L1/                STT service (FastAPI + faster-whisper)
├── L2/                Voice Khata Brain service (FastAPI + NLU + SQLite)
├── src/               L3 PWA frontend (Vite + React)
├── public/            PWA icons, manifest, service worker
├── docker-compose.yml
├── Dockerfile         L3 nginx container build
├── nginx.conf         L3 reverse proxy (/api/l1, /api/l2)
├── .env.example
├── start.sh           (Linux/macOS)
└── start.ps1          (Windows)
```

## Verification: Fresh Clone with No Keys

```bash
git clone <repo>
cd <repo>
.\start.ps1   # Windows  — or —  ./start.sh
```

Expected: browser opens at http://localhost:3000, mic button works via browser
speech API, typed fallback works, ledger persists, offline indicator shows when
network is disconnected. No errors, no "key not set" banners (since defaults
handle everything).
