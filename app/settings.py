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

# Run mode: "api" (FastAPI server) or "local" (batch Excel pipeline)
BOQ_RUN_MODE: str = os.getenv("BOQ_RUN_MODE", "api").strip().lower()

# Local Excel mode paths (relative to project root or absolute)
BOQ_SCHEDULE_XLSX: str = os.getenv("BOQ_SCHEDULE_XLSX", "damac-hyde park_FUTURE.xlsx").strip()
BOQ_INPUT_XLSX: str = os.getenv(
    "BOQ_INPUT_XLSX", "20260325 Price BOQ CIVIL RPPL VHTPL 2A (1).xlsx"
).strip()
BOQ_OUTPUT_XLSX: str = os.getenv("BOQ_OUTPUT_XLSX", "boq_assignments_output.xlsx").strip()
BOQ_NORMALIZED_XLSX: str = os.getenv("BOQ_NORMALIZED_XLSX", "boq_normalized.xlsx").strip()

# Local matching options
BOQ_TOP_K_PER_TASK: int = int(os.getenv("BOQ_TOP_K_PER_TASK", "5"))
BOQ_MATCH_MIN_SCORE: float = float(os.getenv("BOQ_MATCH_MIN_SCORE", "1.0"))
BOQ_ENFORCE_UNIT_MATCH: bool = _get_bool("BOQ_ENFORCE_UNIT_MATCH", True)

