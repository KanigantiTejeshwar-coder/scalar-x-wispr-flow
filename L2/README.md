# L2 Brain Service — Voice-First Digital Khata

FastAPI backend (`:8002`) for **L2 Brain**, the NLU, dialogue manager, and SQLite ledger service for an Indian kirana shopkeeper voice khata.

It is designed to run **out of the box in Lite mode with zero API keys** on CPU-only machines, with an optional **Pro mode** hook for an external OpenAI-compatible LLM endpoint.

---

## Architecture & File Structure

```text
.
├── .env.example                  # Environment variable template (Lite default, optional Pro LLM)
├── Dockerfile                    # Python 3.11-slim CPU image exposing :8002
├── main.py                       # Compatibility entrypoint re-exporting app.main:app
├── requirements.txt              # fastapi, uvicorn[standard], pydantic, python-dotenv
├── app/
│   ├── __init__.py
│   ├── main.py                   # Root FastAPI app ("L2 Service") mounting brain router + CORS
│   └── brain/
│       ├── __init__.py           # Exports brain FastAPI app
│       ├── brain.py              # API routes (/health, /converse, /ledger, /summary, /process)
│       ├── config.py             # Runtime Settings loader from environment / .env
│       ├── dialogue.py           # Turn-by-turn dialogue manager & confirmation state flow
│       ├── ledger.py             # SQLite persistence (customers, ledger, pending_actions, session_state)
│       ├── matcher.py            # Fuzzy + Indian/Hinglish phonetic customer name matcher
│       ├── nlu.py                # Rule-based intent/entity extraction + optional Pro LLM hook
│       └── numbers.py            # Hindi/Hinglish & English spoken-number normalizer
├── scripts/
│   └── benchmark_accuracy.py     # Evaluates NLU + number extraction on tests/dataset_100.json
└── tests/
    ├── dataset_100.json          # 100 realistic Hinglish & English kirana shopkeeper sentences
    └── test_brain.py             # Unit tests for normalizer, matcher, NLU, ledger, and API handlers
```

---

## What Has Been Built

### 1. API Endpoints (`:8002`)
Defined in `app/brain/brain.py` and mounted in `app/main.py`:

- **`GET /health`**
  - Returns service health, active mode, mock flag, and LLM key status (`"configured"` or `"key not set"`):
    ```json
    {
      "status": "ok",
      "mode": "lite",
      "mock_mode": false,
      "llm_status": "key not set"
    }
    ```
- **`POST /converse`**
  - Request (`SessionRequest`):
    ```json
    {
      "session_id": "s1",
      "text": "Ramesh ko do sau pachaas rupay udhaar likh do",
      "language": "hi",
      "confidence": 0.95
    }
    ```
  - Response (`SessionResponse`):
    ```json
    {
      "reply_text": "Ramesh ke 250 rupay udhaar likhun? Haan ya nahi boliye.",
      "language": "hi",
      "action": "credit_given",
      "needs_confirmation": true,
      "ledger_snapshot": []
    }
    ```
- **`GET /ledger?session_id=&limit=20`**
  - Returns recent active (non-reverted) ledger entries (`entries`) and per-customer running balances (`balances`).
- **`GET /summary`**
  - Returns today's totals (`credit_total`, `payment_total`, `net_total`, `entry_count`) and customer balances (`balances`).

---

### 2. Spoken-Number Normalizer (`app/brain/numbers.py`)
Converts digits and spoken Hindi/Hinglish or English number phrases into integers:
- Numeric strings & currency formats: `"Rs 1,250/-"` → `1250`, `"2 sau"` → `200`, `"5 hazaar"` → `5000`.
- Hindi/Hinglish units (`0–99`) and scales (`sau`, `hazaar`, `lakh`): `"do sau pachaas"` → `250`, `"ek hazaar do sau tees"` → `1230`.
- Colloquial Hindi fractional quantities: `"sava sau"` → `125`, `"dedh sau"` → `150`, `"dhai sau"` → `250`, `"sadhe teen sau"` → `350`.
- English numbers: `"two hundred fifty"` → `250`, `"one thousand five hundred"` → `1500`.

---

### 3. Fuzzy & Phonetic Customer Name Matcher (`app/brain/matcher.py`)
Matches spoken customer names against existing customers in SQLite:
- Strips honorifics (`ji`, `bhai`, `bhaiya`, `sahab`, `saab`, `uncle`, `aunty`, `madam`, `sir`).
- Generates an Indian/Hinglish phonetic key (`ph→f`, `bh→b`, `gh→g`, `jh→j`, `kh→k`, `dh→d`, `th→t`, `chh→ch`, `sh→s`, `v→w`, `z→j`, `q→k`, `x→ks`, `aa→a`, `ee/ii→i`, `oo/uu→u`, `ei/ai→e`, repeated letters collapsed).
- Combines text and phonetic `SequenceMatcher` similarity (`0.65 * text + 0.35 * phonetic`).
- Returns `"exact"`, `"fuzzy"`, `"new"`, or `"ambiguous"` (triggered when multiple customers share a first name like `"Ramesh Verma"` and `"Ramesh Gupta"`, or when top candidates score within `0.06` above `0.72`).

---

### 4. Rule-Based NLU & Optional Pro LLM (`app/brain/nlu.py`)
Extracts `{party, type, amount, item}` from Hinglish and English utterances:
- **Intents**:
  - `credit_given` (e.g., *"Ramesh ko do sau pachaas rupay udhaar likh do"*, *"Add 250 credit for Ramesh for atta"*)
  - `payment_received` (e.g., *"Suresh ne 500 jama kiye"*, *"Received 250 from Rajesh"*)
  - `query` — customer balance or daily total (e.g., *"How much does Ramesh owe?"*, *"Aaj ka total hisaab batao"*)
  - `undo` — revert or amount correction (e.g., *"Undo last entry"*, *"last entry galat tha, 150 kar do"*)
  - `confirm_yes` / `confirm_no` — handles pending confirmation turns (`"haan"`, `"yes"`, `"nahi"`, `"no"`, `"cancel"`)
- **Pro Mode Hook**: When `L2_MODE=pro` and both `LLM_API_KEY` and `LLM_BASE_URL` are set, `_maybe_llm_extract` calls the configured chat completions endpoint and falls back to rules on error. If `L2_MODE=pro` without a key, it reports `"key not set"` and uses the rule engine.

---

### 5. Dialogue Manager & SQLite Ledger (`app/brain/dialogue.py`, `app/brain/ledger.py`)
- **SQLite Schema**:
  - `customers`: `id`, `name`, `phonetic_key`, `created_at`
  - `ledger`: `id`, `session_id`, `customer_id`, `party`, `action_type`, `amount`, `signed_delta` (`+amount` for credit, `-amount` for payment), `item`, `raw_text`, `is_reverted`, `created_at`
  - `pending_actions`: `session_id`, `payload_json`, `reason`, `created_at`
  - `session_state`: `session_id`, `low_confidence_streak`, `updated_at`
- **Safety & Confirmation Rules**:
  - **Never saves silently on uncertainty**: stores a pending action in `pending_actions` instead of writing to `ledger`.
  - **Low ASR confidence (`< 0.7`)**: asks to repeat once on the first low-confidence turn; asks for typed fallback on consecutive low-confidence turns.
  - **Confirmation required** for: first entry in a session, new customers, amounts above `LARGE_AMOUNT_THRESHOLD` (`2000`), ambiguous customer matches (asks which candidate), or missing party/amount.
  - **Undo & Correction**: `undo` soft-reverts the latest active entry (`is_reverted = 1`); correction updates the latest active entry's `amount` and `signed_delta`.
  - **Mock Mode**: setting `MOCK_MODE=1` returns a deterministic canned `credit_given` response.
  - **Short Replies**: generates concise single-sentence responses in Hindi/Hinglish (`hi`) or English (`en`).

---

## Configuration

Copy `.env.example` to `.env` if you want to customize settings (optional — Lite defaults work with no `.env` file):

| Variable | Default | Description |
|---|---|---|
| `PORT` | `8002` | Server listen port |
| `DB_PATH` | `ledger.db` | SQLite database file path |
| `MOCK_MODE` | `0` | Set `1` to return canned mock responses |
| `L2_MODE` | `lite` | `lite` (rule-based CPU) or `pro` (optional LLM hook) |
| `LLM_API_KEY` | `""` | API key for Pro LLM (optional; reports `"key not set"` when empty) |
| `LLM_BASE_URL` | `""` | OpenAI-compatible endpoint URL for Pro LLM |
| `LLM_MODEL` | `Qwen/Qwen2.5-7B-Instruct` | Model identifier sent to `LLM_BASE_URL` |
| `LARGE_AMOUNT_THRESHOLD` | `2000` | Amounts strictly above this always ask confirmation |
| `LOW_CONFIDENCE_THRESHOLD` | `0.7` | Confidence below this triggers repeat / typed fallback |

---

## Running Locally & With Docker

### Local Python
```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8002
```

### Docker (Lite CPU default, no keys needed)
```bash
docker build -t l2-brain .
docker run --rm -p 8002:8002 l2-brain
```

---

## Tests & Accuracy Benchmark

Run all 15 unit tests (`tests/test_brain.py`):
```bash
python -m unittest discover -s tests -v
```

Run the 100-sentence Hinglish & English accuracy benchmark (`tests/dataset_100.json`):
```bash
python scripts/benchmark_accuracy.py
```

Observed results on the current codebase:
- **Unit tests**: 15 / 15 passing (`0.520s`)
- **100-sentence benchmark**: `100.0%` intent accuracy, `100.0%` amount accuracy, `100.0%` party accuracy, `100.0%` exact-match accuracy (`3.26 ms` total)
