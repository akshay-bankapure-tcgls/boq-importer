from __future__ import annotations

from pathlib import Path

from .excel_io import (
    ParsedBoqItem,
    iter_normalized_boq_rows,
    parse_schedule,
    write_normalized_boq_workbook,
    write_task_boq_workbook,
)
from .matcher import suggest_for_activity
from .models import BoqItemIn, SuggestOptions, SuggestionOut
from .settings import (
    BOQ_ENFORCE_UNIT_MATCH,
    BOQ_INPUT_XLSX,
    BOQ_MATCH_MIN_SCORE,
    BOQ_NORMALIZED_XLSX,
    BOQ_OUTPUT_XLSX,
    BOQ_SCHEDULE_XLSX,
    BOQ_TOP_K_PER_TASK,
)


def run_local() -> Path:
    """Parse schedule + BOQ Excel files, match, and write task-centric output."""
    root = Path.cwd()
    schedule_path = Path(BOQ_SCHEDULE_XLSX)
    boq_path = Path(BOQ_INPUT_XLSX)
    output_path = Path(BOQ_OUTPUT_XLSX)
    normalized_path = Path(BOQ_NORMALIZED_XLSX)

    if not schedule_path.is_absolute():
        schedule_path = root / schedule_path
    if not boq_path.is_absolute():
        boq_path = root / boq_path
    if not output_path.is_absolute():
        output_path = root / output_path
    if not normalized_path.is_absolute():
        normalized_path = root / normalized_path

    if not schedule_path.exists():
        raise FileNotFoundError(f"Schedule file not found: {schedule_path}")
    if not boq_path.exists():
        raise FileNotFoundError(f"BOQ file not found: {boq_path}")

    normalized_rows = iter_normalized_boq_rows(boq_path)
    write_normalized_boq_workbook(normalized_rows, normalized_path)

    activities = parse_schedule(schedule_path)
    parsed_boq = [
        ParsedBoqItem(
            item=BoqItemIn(
                sno=r.seq,
                description=r.description,
                unit=r.unit,
                category=r.category,
            ),
            original_sno=r.original_sno,
            normalized_sno=r.normalized_sno,
        )
        for r in normalized_rows
        if r.row_kind == "line_item" and r.seq is not None
    ]
    boq_items: list[BoqItemIn] = [p.item for p in parsed_boq]

    options = SuggestOptions(
        topK=BOQ_TOP_K_PER_TASK,
        minScore=BOQ_MATCH_MIN_SCORE,
        enforceUnitMatch=BOQ_ENFORCE_UNIT_MATCH,
        enforceCategoryMatch=False,
    )

    suggestions_by_id: dict[str, list[SuggestionOut]] = {}
    for activity in activities:
        suggestions_by_id[activity.id] = suggest_for_activity(activity, boq_items, options)

    result = write_task_boq_workbook(
        activities,
        suggestions_by_id,
        parsed_boq,
        output_path,
        top_k=BOQ_TOP_K_PER_TASK,
    )

    matched = sum(len(s) for s in suggestions_by_id.values())
    line_items = sum(1 for r in normalized_rows if r.row_kind == "line_item")
    print(f"Wrote normalized BOQ ({len(normalized_rows)} rows, {line_items} line items) to {normalized_path}")
    print(f"Parsed {len(activities)} tasks, {len(boq_items)} BOQ lines")
    print(f"Wrote {matched} task-BOQ suggestions to {result}")
    return result
