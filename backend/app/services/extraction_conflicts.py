"""Pure conflict detection for persisted extraction candidates."""

from collections.abc import Iterable, Mapping
from datetime import date


def _payload(candidate: Mapping[str, object]) -> Mapping[str, object]:
    value = candidate.get("payload")
    return value if isinstance(value, Mapping) else {}


def _due_date(candidate: Mapping[str, object]) -> date | None:
    value = _payload(candidate).get("due_at")
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def _title(candidate: Mapping[str, object]) -> str:
    value = _payload(candidate).get("title")
    return " ".join(value.split()).casefold() if isinstance(value, str) else ""


def detect_conflicts(
    candidate: Mapping[str, object], existing: Iterable[Mapping[str, object]]
) -> list[dict[str, object]]:
    """Return unresolved duplicate and deadline conflicts without side effects."""
    title = _title(candidate)
    due_at = _due_date(candidate)
    kind = candidate.get("type")
    candidate_id = candidate.get("id")
    if not title or kind not in {"task", "deadline"}:
        return []

    conflicts = []
    for other in existing:
        other_due = _due_date(other)
        other_kind = other.get("type")
        if _title(other) != title or other_kind not in {"task", "deadline"}:
            continue
        if due_at is not None and other_due is not None and due_at != other_due:
            conflict_type = "deadline_mismatch"
            description = f"{_payload(candidate).get('title')} has different explicit due dates."
        elif due_at == other_due:
            conflict_type = "duplicate_suspect"
            description = f"{_payload(candidate).get('title')} may be a duplicate."
        else:
            continue
        conflicts.append(
            {
                "type": conflict_type,
                "candidate_id": candidate_id,
                "conflicting_candidate_id": other.get("id"),
                "description": description,
            }
        )
    return conflicts
