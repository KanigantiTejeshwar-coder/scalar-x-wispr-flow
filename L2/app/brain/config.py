import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@dataclass(frozen=True)
class Settings:
    """Runtime configuration loaded from environment variables."""

    db_path: str
    mock_mode: bool
    l2_mode: str
    llm_api_key: str
    llm_base_url: str
    llm_model: str
    large_amount_threshold: int
    low_confidence_threshold: float
    port: int

    @property
    def llm_key_status(self) -> str:
        return "configured" if self.llm_api_key else "key not set"


def get_settings() -> Settings:
    """Read current environment settings so tests and runtime overrides apply immediately."""
    mode = os.getenv("L2_MODE", "lite").strip().lower()
    if mode not in {"lite", "pro"}:
        mode = "lite"

    return Settings(
        db_path=os.getenv("DB_PATH", "ledger.db"),
        mock_mode=os.getenv("MOCK_MODE", "0").strip() == "1",
        l2_mode=mode,
        llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
        llm_base_url=os.getenv("LLM_BASE_URL", "").strip(),
        llm_model=os.getenv("LLM_MODEL", "Qwen/Qwen2.5-7B-Instruct").strip(),
        large_amount_threshold=int(os.getenv("LARGE_AMOUNT_THRESHOLD", "2000")),
        low_confidence_threshold=float(os.getenv("LOW_CONFIDENCE_THRESHOLD", "0.7")),
        port=int(os.getenv("PORT", "8002")),
    )
