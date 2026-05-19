from __future__ import annotations

import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .llm_grok import GrokClient
from .matcher import suggest_activity_for_boq_item, suggest_for_activity, top_candidates_for_boq_item
from .models import (
    ActivitySuggestionsOut,
    BoqToActivitySuggestionOut,
    SuggestBoqAssignmentsResponse,
    SuggestRequest,
    SuggestResponse,
)
from .settings import BOQ_RUN_MODE, LLM_RERANK_CANDIDATE_K, LLM_RERANK_ENABLED

if BOQ_RUN_MODE == "local":
    from .local_runner import run_local

    run_local()
    sys.exit(0)


def build_suggestions(req: SuggestRequest) -> SuggestResponse:
    results: list[ActivitySuggestionsOut] = []
    for a in req.activities:
        suggestions = suggest_for_activity(a, req.boqItems, req.options)
        results.append(ActivitySuggestionsOut(activityId=a.id, suggestions=suggestions))
    return SuggestResponse(results=results)


app = FastAPI(title="BOQ Matcher Service", version="0.1.0")
_grok = GrokClient()

# Allow browser calls from the frontend dev server (and other local origins).
# Without this, the browser preflight (OPTIONS) will fail and block requests.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/boq-matching/suggest", response_model=SuggestResponse)
def suggest(req: SuggestRequest) -> SuggestResponse:
    return build_suggestions(req)


@app.post("/v1/boq-matching/suggest-assignments", response_model=SuggestBoqAssignmentsResponse)
def suggest_assignments(req: SuggestRequest) -> SuggestBoqAssignmentsResponse:
    """
    For each BOQ line, suggest the best matching activityId (or null).
    This shape aligns with the schedule flow: BOQ line -> activity assignment.
    """
    out: list[BoqToActivitySuggestionOut] = []
    for item in req.boqItems:
        activity_id, score, reasons = suggest_activity_for_boq_item(item, req.activities, req.options)

        # Optional LLM rerank: pick among top heuristic candidates (never breaks core flow).
        if LLM_RERANK_ENABLED and _grok.enabled and activity_id is not None:
            cands = top_candidates_for_boq_item(item, req.activities, req.options, LLM_RERANK_CANDIDATE_K)
            if len(cands) >= 2:
                system = (
                    "You are an expert construction quantity surveyor assistant. "
                    "Given one BOQ line and candidate schedule activities, choose the single best activity id. "
                    "You must follow unit/category constraints already applied in candidates. "
                    "Return ONLY valid JSON with keys: activityId (string|null), confidence (0..1)."
                )
                user = {
                    "boq": {
                        "sno": item.sno,
                        "description": item.description,
                        "unit": item.unit,
                        "category": item.category,
                    },
                    "candidates": [
                        {
                            "activityId": a.id,
                            "name": a.name,
                            "category": a.category,
                            "unit": a.unit,
                            "heuristicScore": s,
                            "heuristicReasons": rs,
                        }
                        for (a, s, rs) in cands
                    ],
                }
                try:
                    llm = _grok.chat_json(system=system, user=str(user))
                    picked = llm.get("activityId", None)
                    if picked is None or picked == "" or picked == "null":
                        pass
                    else:
                        # Accept only if it is one of the candidate IDs.
                        cand_ids = {a.id for (a, _, _) in cands}
                        if picked in cand_ids:
                            activity_id = picked
                except Exception:
                    # fallback to heuristics
                    pass
        out.append(
            BoqToActivitySuggestionOut(
                boqSno=item.sno,
                activityId=activity_id,
                score=score,
                reasons=reasons,
            )
        )
    return SuggestBoqAssignmentsResponse(results=out)
