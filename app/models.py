from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ActivityIn(BaseModel):
    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    category: str | None = None
    unit: str | None = None


class BoqItemIn(BaseModel):
    sno: int
    description: str = Field(..., min_length=1)
    unit: str | None = None
    category: str | None = None


class SuggestOptions(BaseModel):
    topK: int = Field(default=5, ge=1, le=50)
    minScore: float = Field(default=1.0, ge=0.0)
    enforceUnitMatch: bool = True
    enforceCategoryMatch: bool = False


class SuggestRequest(BaseModel):
    activities: list[ActivityIn] = Field(default_factory=list)
    boqItems: list[BoqItemIn] = Field(default_factory=list)
    options: SuggestOptions = Field(default_factory=SuggestOptions)


ReasonCode = Literal[
    "token_overlap",
    "prefix_contains",
    "numeric_match",
    "unit_match",
    "category_match",
]


class SuggestionOut(BaseModel):
    boqSno: int
    score: float
    reasons: list[ReasonCode]


class ActivitySuggestionsOut(BaseModel):
    activityId: str
    suggestions: list[SuggestionOut]


class SuggestResponse(BaseModel):
    results: list[ActivitySuggestionsOut]


class BoqToActivitySuggestionOut(BaseModel):
    boqSno: int
    activityId: str | None = None
    score: float | None = None
    reasons: list[ReasonCode] = Field(default_factory=list)


class SuggestBoqAssignmentsResponse(BaseModel):
    results: list[BoqToActivitySuggestionOut]

