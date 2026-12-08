import re
from collections.abc import Sequence
from datetime import date, datetime

_TASK = re.compile(r"^\s*(?:task|todo|action)\s*:\s*(.+?)\s*$", re.IGNORECASE)
_DATE = re.compile(
    r"(?<!\d)(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|"
    r"\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9}\.?\s+\d{4}|"
    r"[A-Za-z]{3,9}\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4})(?!\d)",
    re.IGNORECASE,
)
_AMBIGUOUS_DATE = re.compile(r"(?<!\d)\d{1,2}/\d{1,2}/\d{4}(?!\d)")
_CUE = re.compile(r"\b(?:due|deadline|submit|exam|assignment|quiz)\b", re.IGNORECASE)
_MONTH_FORMATS = ("%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y")


def _parse_date(value: str) -> str | None:
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            return None
    cleaned = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", value, flags=re.IGNORECASE)
    cleaned = cleaned.replace(",", "").replace(".", "")
    for fmt in _MONTH_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _title(body: str, date_matches: list[re.Match]) -> str:
    for match in reversed(date_matches):
        body = body[: match.start()] + body[match.end() :]
    body = body.rstrip(" ,:;.\t")
    body = re.sub(r"\bdeadline\s+is\s+not\s+stated\s*$", "", body, flags=re.I)
    body = re.sub(r"\b(?:is\s+)?(?:due|deadline)\s*[:,-]?\s*$", "", body, flags=re.I)
    body = re.sub(r"\b(?:by|on|or)(?:\s+(?:by|on|or))*\s*$", "", body, flags=re.I)
    return body.strip(" ,:;.\t")


def extract_candidates(source_item_id: int, chunks: Sequence[tuple[str, dict]]) -> list[dict]:
    candidates = []
    for text, locator in chunks:
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            explicit = _TASK.match(line)
            body = explicit.group(1).strip() if explicit else line
            date_matches = list(_DATE.finditer(body))
            date_match = date_matches[0] if date_matches else None
            ambiguous = _AMBIGUOUS_DATE.search(body)
            if not explicit and not _CUE.search(body):
                continue
            if not explicit and not (date_match or re.search(r"\b(?:due|deadline)\b", body, re.I)):
                continue
            due = _parse_date(date_match.group(1)) if date_match else None
            flags = []
            if ambiguous or len(date_matches) > 1:
                due = None
                due_evidence = None
                flags.append("ambiguous_date")
            elif due:
                due_evidence = date_match.group(1)
            else:
                due_evidence = None
                flags.append("no_deadline")
            title = _title(body, date_matches)
            if not explicit and title.casefold().rstrip(" .") in {
                "the",
                "the deadline is",
                "deadline",
                "due date",
            }:
                continue
            if not title or line not in text:
                continue
            confidence = 0.9 if due else 0.75
            payload = {
                "title": title,
                "description": None,
                "due_at": due,
                "due_precision": "date_only" if due else "none",
                "due_evidence": due_evidence,
                "source_item_id": source_item_id,
                "source_locator": locator,
                "confidence": confidence,
                "flags": flags,
                "extracted_by": "rule",
            }
            candidates.append(
                {
                    "type": "task",
                    "payload": payload,
                    "evidence_text": line,
                    "locator": locator,
                    "confidence": confidence,
                }
            )
    return candidates
