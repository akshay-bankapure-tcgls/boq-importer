from __future__ import annotations

import os

from dotenv import load_dotenv


# Load `boq-matcher-service/.env` (local dev) if present.
load_dotenv()


def _get_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "y", "on")


GROK_API_KEY: str = os.getenv("GROK_API_KEY", "").strip()
GROK_BASE_URL: str = os.getenv("GROK_BASE_URL", "https://api.x.ai/v1").strip().rstrip("/")
GROK_MODEL: str = os.getenv("GROK_MODEL", "grok-2-latest").strip()

# Hybrid matching controls
LLM_RERANK_ENABLED: bool = _get_bool("LLM_RERANK_ENABLED", True)
LLM_RERANK_CANDIDATE_K: int = int(os.getenv("LLM_RERANK_CANDIDATE_K", "8"))
LLM_TIMEOUT_SECONDS: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "10"))

