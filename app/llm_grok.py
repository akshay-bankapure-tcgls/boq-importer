from __future__ import annotations

import json
import re
from typing import Any

import httpx

from .settings import GROK_API_KEY, GROK_BASE_URL, GROK_MODEL, LLM_TIMEOUT_SECONDS


_JSON_BLOCK_RE = re.compile(r"\{[\s\S]*\}", re.MULTILINE)


class GrokClient:
    def __init__(self) -> None:
        self._key = GROK_API_KEY
        self._base = GROK_BASE_URL
        self._model = GROK_MODEL

    @property
    def enabled(self) -> bool:
        return bool(self._key)

    def chat_json(self, *, system: str, user: str) -> dict[str, Any]:
        """
        Calls xAI legacy Chat Completions endpoint and returns parsed JSON from assistant content.
        Raises on network / parsing errors.
        """
        url = f"{self._base}/chat/completions"
        headers = {
            "content-type": "application/json",
            "authorization": f"Bearer {self._key}",
        }
        payload = {
            "model": self._model,
            "stream": False,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }

        with httpx.Client(timeout=httpx.Timeout(LLM_TIMEOUT_SECONDS)) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        content = (
            (((data.get("choices") or [])[0] or {}).get("message") or {}).get("content")  # type: ignore[union-attr]
            or ""
        )
        content = content.strip()
        if not content:
            raise ValueError("Empty LLM response content")

        # Prefer raw JSON; otherwise extract first {...} block.
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            m = _JSON_BLOCK_RE.search(content)
            if not m:
                raise
            return json.loads(m.group(0))

