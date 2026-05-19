from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import openpyxl
from openpyxl import Workbook

from .models import ActivityIn, BoqItemIn, SuggestionOut

SCHEDULE_SHEET = "Task_Table"
BOQ_SHEET = "Final BOQ"
LEAF_INDENT_SPACES = 12
SECTION_INDENT_SPACES = 8
DESC_TRUNCATE = 120


@dataclass(frozen=True)
class ParsedBoqItem:
    item: BoqItemIn
    original_sno: str | None = None


def _cell_str(val: object) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def _leading_spaces(s: str) -> int:
    return len(s) - len(s.lstrip(" "))


def parse_schedule(path: str | Path) -> list[ActivityIn]:
    """Parse MS Project Task_Table export; return leaf tasks (12-space indent)."""
    path = Path(path)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb[SCHEDULE_SHEET]
        section_category: str | None = None
        activities: list[ActivityIn] = []

        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row or row[0] is None:
                continue
            raw_name = row[3]
            if raw_name is None:
                continue
            name_str = str(raw_name)
            stripped = name_str.strip()
            if not stripped:
                continue

            indent = _leading_spaces(name_str)
            if indent == SECTION_INDENT_SPACES:
                section_category = stripped
                continue

            if indent != LEAF_INDENT_SPACES:
                continue

            task_id = str(row[0]).strip()
            if not task_id:
                continue

            activities.append(
                ActivityIn(
                    id=task_id,
                    name=stripped,
                    category=section_category,
                    unit=None,
                )
            )
        return activities
    finally:
        wb.close()


def parse_boq(path: str | Path) -> list[ParsedBoqItem]:
    """Parse Final BOQ sheet; assign sequential sno 1..N for matching."""
    path = Path(path)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb[BOQ_SHEET]
        current_section: str | None = None
        pending_description: str | None = None
        items: list[ParsedBoqItem] = []
        seq = 0

        for row in ws.iter_rows(min_row=9, values_only=True):
            sno_raw = row[0] if row else None
            desc = _cell_str(row[1] if len(row) > 1 else None)
            unit = _cell_str(row[2] if len(row) > 2 else None)

            if desc and not unit:
                pending_description = desc
                if sno_raw is not None:
                    current_section = desc
                continue

            if not unit:
                pending_description = None
                continue

            if not desc and pending_description:
                desc = pending_description
            pending_description = None

            if not desc:
                continue

            seq += 1
            original_sno = str(sno_raw).strip() if sno_raw is not None else None
            items.append(
                ParsedBoqItem(
                    item=BoqItemIn(
                        sno=seq,
                        description=desc,
                        unit=unit,
                        category=current_section,
                    ),
                    original_sno=original_sno,
                )
            )
        return items
    finally:
        wb.close()


def _format_boq_cell(
    suggestion: SuggestionOut,
    boq_by_sno: dict[int, ParsedBoqItem],
) -> str:
    parsed = boq_by_sno.get(suggestion.boqSno)
    if not parsed:
        return f"[#{suggestion.boqSno}] (score {suggestion.score:.1f})"
    item = parsed.item
    desc = item.description
    if len(desc) > DESC_TRUNCATE:
        desc = desc[: DESC_TRUNCATE - 1] + "…"
    orig = f" sr={parsed.original_sno}" if parsed.original_sno else ""
    unit = item.unit or ""
    return f"[#{item.sno}{orig}] (score {suggestion.score:.1f}) {desc} [{unit}]"


def write_task_boq_workbook(
    activities: list[ActivityIn],
    suggestions_by_id: dict[str, list[SuggestionOut]],
    boq_items: list[ParsedBoqItem],
    output_path: str | Path,
    *,
    top_k: int,
) -> Path:
    """Write task-centric workbook with boq_1 .. boq_N columns."""
    output_path = Path(output_path)
    boq_by_sno = {p.item.sno: p for p in boq_items}
    matched_snos: set[int] = set()

    for suggestions in suggestions_by_id.values():
        for s in suggestions:
            matched_snos.add(s.boqSno)

    wb = Workbook()
    ws = wb.active
    ws.title = "Task_BOQ_Assignments"

    headers = ["Task ID", "Task Name", "Category"] + [f"boq_{i}" for i in range(1, top_k + 1)]
    ws.append(headers)

    for activity in activities:
        suggestions = suggestions_by_id.get(activity.id, [])
        row: list[str | None] = [
            activity.id,
            activity.name,
            activity.category,
        ]
        for i in range(top_k):
            if i < len(suggestions):
                row.append(_format_boq_cell(suggestions[i], boq_by_sno))
            else:
                row.append(None)
        ws.append(row)

    unmatched = [p for p in boq_items if p.item.sno not in matched_snos]
    if unmatched:
        ws2 = wb.create_sheet("BOQ_Unmatched")
        ws2.append(["BOQ #", "Original SR", "Description", "Unit", "Category"])
        for p in unmatched:
            item = p.item
            ws2.append(
                [
                    item.sno,
                    p.original_sno,
                    item.description[:500] if len(item.description) > 500 else item.description,
                    item.unit,
                    item.category,
                ]
            )

    wb.save(output_path)
    return output_path
