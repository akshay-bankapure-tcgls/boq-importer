# BOQ Matcher Service (prototype)

Small standalone Python backend to **suggest BOQ ↔ activity mappings** using:

- **Heuristics** (deterministic scoring + hard constraints like unit/category)
- Optional future **LLM rerank** (not enabled in this prototype)

This is intended to be plugged into your main backend later.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8099
```

## Environment

Create `boq-matcher-service/.env`:

```bash
GROK_API_KEY=***your key***
# Optional:
LLM_RERANK_ENABLED=true
GROK_MODEL=grok-2-latest
GROK_BASE_URL=https://api.x.ai/v1
LLM_RERANK_CANDIDATE_K=8
LLM_TIMEOUT_SECONDS=10
```

Health check:

```bash
curl http://localhost:8099/health
```

## API

### `POST /v1/boq-matching/suggest`

Request body:

```json
{
  "activities": [
    { "id": "A1", "name": "Internal plaster 12mm", "category": "Finishes", "unit": "m2" }
  ],
  "boqItems": [
    { "sno": 10, "description": "12mm cement plaster - internal", "unit": "m2", "category": "Finishes" }
  ],
  "options": {
    "topK": 5,
    "minScore": 1,
    "enforceUnitMatch": true,
    "enforceCategoryMatch": false
  }
}
```

Response body:

```json
{
  "results": [
    {
      "activityId": "A1",
      "suggestions": [
        { "boqSno": 10, "score": 7.5, "reasons": ["token_overlap", "unit_match", "category_match"] }
      ]
    }
  ]
}
```

### `POST /v1/boq-matching/suggest-assignments`

Returns best activity assignment per BOQ line (the shape needed for “Load BOQ into schedule”).

```json
{
  "results": [
    { "boqSno": 10, "activityId": "A1", "score": 7.5, "reasons": ["token_overlap", "unit_match"] }
  ]
}
```

