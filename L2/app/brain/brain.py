from typing import Any, Dict, List

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .config import get_settings
from .dialogue import process_converse
from .ledger import (
    get_all_customer_balances,
    get_daily_totals,
    get_ledger_snapshot,
    init_db,
)


class SessionRequest(BaseModel):
    session_id: str = Field(..., description="Unique ID for the conversation session")
    text: str = Field(..., description="User spoken or typed text")
    language: str = Field(default="hi", description="Language code (e.g., 'hi', 'en')")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence score from ASR")


class SessionResponse(BaseModel):
    reply_text: str = Field(..., description="Short reply (<= 12 words)")
    language: str = Field(..., description="Language code")
    action: str = Field(..., description="Action type (credit_given, payment_received, query, undo)")
    needs_confirmation: bool = Field(..., description="Whether user confirmation is required")
    ledger_snapshot: List[Dict[str, Any]] = Field(..., description="Recent ledger entries")


app = FastAPI(title="L2 Brain Service", version="0.2.0")


@app.on_event("startup")
async def startup_event() -> None:
    settings = get_settings()
    init_db(settings.db_path)


@app.get("/health")
def health() -> Dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "mode": settings.l2_mode,
        "mock_mode": settings.mock_mode,
        "llm_status": settings.llm_key_status,
    }


@app.post("/converse", response_model=SessionResponse)
def converse(payload: SessionRequest) -> SessionResponse:
    settings = get_settings()
    init_db(settings.db_path)
    result = process_converse(
        session_id=payload.session_id,
        text=payload.text,
        language=payload.language,
        confidence=payload.confidence,
        settings=settings,
    )
    return SessionResponse(**result)


@app.get("/ledger")
def ledger(session_id: str = "", limit: int = 20) -> Dict[str, Any]:
    settings = get_settings()
    init_db(settings.db_path)
    entries = get_ledger_snapshot(
        settings.db_path,
        session_id=session_id or None,
        limit=limit,
    )
    balances = get_all_customer_balances(settings.db_path)
    return {"entries": entries, "balances": balances}


@app.get("/summary")
def summary() -> Dict[str, Any]:
    settings = get_settings()
    init_db(settings.db_path)
    return {
        "daily": get_daily_totals(settings.db_path),
        "balances": get_all_customer_balances(settings.db_path),
    }
