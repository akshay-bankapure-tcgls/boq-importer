from __future__ import annotations

import re
from dataclasses import dataclass

from .models import ActivityIn, BoqItemIn, SuggestOptions, SuggestionOut


_NON_WORD_RE = re.compile(r"[^\w\s]+", re.UNICODE)
_WS_RE = re.compile(r"\s+", re.UNICODE)
_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")


def _norm(s: str) -> str:
    s = s.strip().lower()
    s = _NON_WORD_RE.sub(" ", s)
    s = _WS_RE.sub(" ", s).strip()
    return s


def _norm_unit(u: str | None) -> str | None:
    if not u:
        return None
    u = _norm(u)
    # common normalizations for BOQ units
    u = u.replace("sqm", "m2").replace("sq m", "m2").replace("sq.m", "m2")
    u = u.replace("sqft", "ft2").replace("sq ft", "ft2")
    u = u.replace("cum", "m3").replace("cu m", "m3").replace("cu.m", "m3")
    u = u.replace("nos", "no").replace("numbers", "no").replace("number", "no")
    u = u.replace("pcs", "no").replace("piece", "no").replace("pieces", "no")
    u = u.replace("metre", "m").replace("meter", "m").replace("meters", "m")
    u = u.replace("mm2", "mm^2")  # keep distinct; rarely used but avoid collapsing to m2
    u = u.replace("m²", "m2").replace("m³", "m3").replace("ft²", "ft2")
    u = u.replace(" ", "")
    return u or None


def _tokens(s: str) -> set[str]:
    s = _norm(s)
    if not s:
        return set()
    toks = [t for t in s.split(" ") if len(t) > 2]
    return set(toks)


def _numbers(s: str) -> set[str]:
    return set(_NUM_RE.findall(s or ""))


@dataclass(frozen=True)
class ScoreResult:
    score: float
    reasons: list[str]


def score_match(activity: ActivityIn, boq: BoqItemIn, options: SuggestOptions) -> ScoreResult | None:
    a_name = activity.name or ""
    b_desc = boq.description or ""

    a_unit = _norm_unit(activity.unit)
    b_unit = _norm_unit(boq.unit)
    if options.enforceUnitMatch and a_unit and b_unit and a_unit != b_unit:
        return None

    a_cat = _norm(activity.category or "")
    b_cat = _norm(boq.category or "")
    if options.enforceCategoryMatch and a_cat and b_cat and a_cat != b_cat:
        return None

    score = 0.0
    reasons: list[str] = []

    a_toks = _tokens(a_name)
    b_toks = _tokens(f"{b_desc} {boq.category or ''}")
    overlap = len(a_toks.intersection(b_toks))
    if overlap:
        score += float(overlap)
        reasons.append("token_overlap")

    # light prefix containment (mirrors existing frontend logic but a bit safer)
    a_norm = _norm(a_name)
    b_norm = _norm(b_desc)
    slice_len = 12
    if len(b_norm) >= slice_len and b_norm[:slice_len] and b_norm[:slice_len] in a_norm:
        score += 2.0
        reasons.append("prefix_contains")
    if len(a_norm) >= slice_len and a_norm[:slice_len] and a_norm[:slice_len] in b_norm:
        score += 2.0
        reasons.append("prefix_contains")

    # numbers/spec hints (e.g. 12mm, 150, etc.) — boost if both mention same number tokens
    nums = _numbers(a_name).intersection(_numbers(b_desc))
    if nums:
        score += 1.5
        reasons.append("numeric_match")

    if a_unit and b_unit and a_unit == b_unit:
        score += 0.75
        reasons.append("unit_match")

    if a_cat and b_cat and a_cat == b_cat:
        score += 0.5
        reasons.append("category_match")

    if score < options.minScore:
        return None

    # dedupe reasons but keep stable order
    seen: set[str] = set()
    ordered_reasons: list[str] = []
    for r in reasons:
        if r in seen:
            continue
        seen.add(r)
        ordered_reasons.append(r)

    return ScoreResult(score=score, reasons=ordered_reasons)


def suggest_for_activity(
    activity: ActivityIn,
    boq_items: list[BoqItemIn],
    options: SuggestOptions,
) -> list[SuggestionOut]:
    scored: list[tuple[float, int, list[str]]] = []
    for item in boq_items:
        r = score_match(activity, item, options)
        if not r:
            continue
        scored.append((r.score, item.sno, r.reasons))

    scored.sort(key=lambda t: (t[0], -t[1]), reverse=True)
    top = scored[: options.topK]
    return [
        SuggestionOut(boqSno=sno, score=score, reasons=reasons) for (score, sno, reasons) in top
    ]


def suggest_activity_for_boq_item(
    boq_item: BoqItemIn,
    activities: list[ActivityIn],
    options: SuggestOptions,
) -> tuple[str | None, float | None, list[str]]:
    best_activity_id: str | None = None
    best_score: float | None = None
    best_reasons: list[str] = []

    for a in activities:
        r = score_match(a, boq_item, options)
        if not r:
            continue
        if best_score is None or r.score > best_score:
            best_activity_id = a.id
            best_score = r.score
            best_reasons = r.reasons

    return best_activity_id, best_score, best_reasons


def top_candidates_for_boq_item(
    boq_item: BoqItemIn,
    activities: list[ActivityIn],
    options: SuggestOptions,
    k: int,
) -> list[tuple[ActivityIn, float, list[str]]]:
    """
    Returns top-K heuristic candidates for LLM rerank.
    Only includes candidates that pass hard constraints + minScore.
    """
    scored: list[tuple[ActivityIn, float, list[str]]] = []
    for a in activities:
        r = score_match(a, boq_item, options)
        if not r:
            continue
        scored.append((a, r.score, r.reasons))

    scored.sort(key=lambda t: t[1], reverse=True)
    return scored[: max(1, k)]

