from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

RowKind = Literal["section", "line_item", "note"]

_ROMAN_RE = re.compile(r"^[IVXLC]+$", re.IGNORECASE)
_DECIMAL_RE = re.compile(r"^\d+(?:\.\d+)*$")
_LETTER_RE = re.compile(r"^[a-z]{1,3}$", re.IGNORECASE)


def normalize_sno_token(raw: object) -> str | None:
    """Strip wrappers like '(a)', 'a.', and whitespace."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    if s.startswith("(") and s.endswith(")"):
        s = s[1:-1].strip()
    if s.endswith("."):
        s = s[:-1].strip()
    return s or None


def classify_sno_token(token: str) -> Literal["roman", "decimal", "letter", "unknown"]:
    # Single letters (a, b, c) are item markers, not Roman numerals.
    if len(token) == 1:
        if _LETTER_RE.match(token):
            return "letter"
        return "unknown"
    if _ROMAN_RE.match(token):
        return "roman"
    if _DECIMAL_RE.match(token):
        return "decimal"
    if _LETTER_RE.match(token):
        return "letter"
    return "unknown"


@dataclass
class HierarchyTracker:
    """
    Build unique dotted paths from hierarchical BOQ serial markers.

    Examples:
      2 -> 2
      2.2 -> 2.2
      a under 2.2 -> 2.2.a
      2.2.1 -> 2.2.1
      (a) under 2.2.1 -> 2.2.1.a
    """

    _decimal_stack: list[str]
    _current_path: str
    _letter_counts: dict[str, int]

    def __init__(self) -> None:
        self._decimal_stack = []
        self._current_path = ""
        self._letter_counts = {}

    @property
    def current_path(self) -> str:
        return self._current_path

    def apply(self, raw: object) -> str:
        token = normalize_sno_token(raw)
        if token is None:
            return self._current_path

        kind = classify_sno_token(token)

        if kind == "roman":
            self._decimal_stack = [token.upper()]
            self._letter_counts = {}
            self._current_path = token.upper()
            return self._current_path

        if kind == "decimal":
            parts = token.split(".")
            self._decimal_stack = [".".join(parts[: i + 1]) for i in range(len(parts))]
            self._letter_counts = {}
            self._current_path = self._decimal_stack[-1]
            return self._current_path

        if kind == "letter":
            letter = token.lower()
            base = self._decimal_stack[-1] if self._decimal_stack else ""
            count_key = f"{base}|{letter}" if base else letter
            count = self._letter_counts.get(count_key, 0) + 1
            self._letter_counts[count_key] = count
            if base:
                self._current_path = (
                    f"{base}.{letter}" if count == 1 else f"{base}.{letter}.{count}"
                )
            else:
                self._current_path = letter if count == 1 else f"{letter}.{count}"
            return self._current_path

        # Unknown token: use as-is under current parent (best effort).
        base = self._decimal_stack[-1] if self._decimal_stack else ""
        self._current_path = f"{base}.{token}" if base else token
        return self._current_path
