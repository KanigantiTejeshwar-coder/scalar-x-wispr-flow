import os
import json
import re
from datetime import datetime, timezone
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Any, Optional
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

SYSTEM_PROMPT = (
    "You are a helpful voice assistant. Keep replies concise (1-2 sentences). "
    "If the user says something that seems like a financial transaction, extract: "
    "amount, category, direction (in/out). Reply naturally, then append a JSON block: "
    "```json\n{...}\n```"
)


def detect_mode() -> tuple[str, str]:
    """Return (mode, llm) tuple based on available config."""
    if OPENAI_API_KEY:
        return "lite", "openai"
    if OLLAMA_BASE_URL:
        return "lite", "ollama"
    return "lite", "echo"


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title="L2 LLM Command Processing Service", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ProcessRequest(BaseModel):
    text: str
    history: List[Any] = []


class LedgerEntry(BaseModel):
    timestamp: str
    input: str
    output: str


class ProcessResponse(BaseModel):
    reply: str
    action: Optional[Any] = None
    ledger_entry: LedgerEntry
    mode: str


async def call_openai(text: str, history: List[Any]) -> str:
    """Call OpenAI gpt-4o-mini via httpx (no SDK)."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for h in history:
        if isinstance(h, dict) and "role" in h and "content" in h:
            messages.append(h)
    messages.append({"role": "user", "content": text})

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": "gpt-4o-mini",
                "messages": messages,
                "max_tokens": 256,
                "temperature": 0.7,
            },
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


async def call_ollama(text: str, history: List[Any]) -> str:
    """Call Ollama llama3.2:1b via httpx."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for h in history:
        if isinstance(h, dict) and "role" in h and "content" in h:
            messages.append(h)
    messages.append({"role": "user", "content": text})

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json={
                "model": "llama3.2:1b",
                "messages": messages,
                "stream": False,
            },
        )
        response.raise_for_status()
        data = response.json()
        return data["message"]["content"]


def echo_reply(text: str) -> str:
    return f"Echo (no LLM configured): {text}"


def extract_action(reply: str) -> Optional[dict]:
    """Try to extract a JSON block from the reply."""
    pattern = r"```json\s*(.*?)\s*```"
    match = re.search(pattern, reply, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    return None


@app.get("/health")
async def health():
    _, llm = detect_mode()
    # Try to verify ollama connectivity if that's the chosen backend
    if llm == "ollama":
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                await client.get(f"{OLLAMA_BASE_URL}/api/tags")
        except Exception:
            llm = "ollama"  # still report ollama even if unreachable
    return {"status": "ok", "mode": "lite", "llm": llm}


@app.post("/process", response_model=ProcessResponse)
async def process(req: ProcessRequest):
    text = req.text.strip()
    timestamp = datetime.now(timezone.utc).isoformat()
    llm = "echo"
    reply = ""

    if OPENAI_API_KEY:
        try:
            reply = await call_openai(text, req.history)
            llm = "openai"
        except Exception as e:
            reply = f"OpenAI error: {e}. Echo fallback: {text}"
            llm = "echo"
    elif OLLAMA_BASE_URL:
        try:
            reply = await call_ollama(text, req.history)
            llm = "ollama"
        except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError) as e:
            reply = echo_reply(text)
            llm = "echo"
        except Exception as e:
            reply = echo_reply(text)
            llm = "echo"
    else:
        reply = echo_reply(text)
        llm = "echo"

    action = extract_action(reply)

    ledger_entry = LedgerEntry(
        timestamp=timestamp,
        input=text,
        output=reply,
    )

    return ProcessResponse(
        reply=reply,
        action=action,
        ledger_entry=ledger_entry,
        mode="lite",
    )
