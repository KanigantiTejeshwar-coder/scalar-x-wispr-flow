from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import get_settings
from .dialogue import process_converse
from .ledger import (
    get_all_customer_balances,
    get_daily_totals,
    get_ledger_snapshot,
    get_pending_action,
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
    pending_reason: Optional[str] = Field(default=None, description="Reason confirmation/clarification is needed")
    candidates: List[str] = Field(default_factory=list, description="Candidate names when ambiguous")


class ProcessRequest(BaseModel):
    text: str
    history: List[Any] = Field(default_factory=list)
    session_id: str = "default"
    language: str = "en"
    confidence: float = 1.0


class ProcessResponse(BaseModel):
    reply: str
    action: Optional[Any] = None
    ledger_entry: Dict[str, Any]
    mode: str
    ledger_snapshot: List[Dict[str, Any]] = Field(default_factory=list)


app = FastAPI(title="L2 Brain Service", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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
    if result.get("needs_confirmation") and "pending_reason" not in result:
        pending = get_pending_action(settings.db_path, payload.session_id)
        if pending:
            result["pending_reason"] = pending.get("reason")
            result["candidates"] = pending.get("candidates", [])
        elif payload.confidence < settings.low_confidence_threshold:
            result["pending_reason"] = "low_confidence"
    return SessionResponse(**result)


@app.post("/process", response_model=ProcessResponse)
def process_compat(payload: ProcessRequest) -> ProcessResponse:
    """Compatibility adapter for clients calling the legacy /process endpoint."""
    settings = get_settings()
    init_db(settings.db_path)
    result = process_converse(
        session_id=payload.session_id,
        text=payload.text,
        language=payload.language,
        confidence=payload.confidence,
        settings=settings,
    )
    action_obj: Optional[Dict[str, Any]] = None
    if result["needs_confirmation"]:
        action_obj = {
            "type": result["action"],
            "requiresConfirmation": True,
            "description": result["reply_text"],
        }
    return ProcessResponse(
        reply=result["reply_text"],
        action=action_obj,
        ledger_entry={
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "input": payload.text,
            "output": result["reply_text"],
        },
        mode=settings.l2_mode,
        ledger_snapshot=result["ledger_snapshot"],
    )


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
