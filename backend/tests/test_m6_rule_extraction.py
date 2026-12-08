from app.services.rule_extraction import extract_candidates

SOURCE_ID = 17
LOCATOR = {"kind": "lines", "start": 3, "end": 3}


def extract(text):
    return extract_candidates(SOURCE_ID, [(text, LOCATOR)])


def test_labelled_rules_only_evaluation_set():
    cases = [
        ("Task: Submit the report by 2026-04-03.", "Submit the report", "2026-04-03", []),
        ("TODO: Call the dentist", "Call the dentist", None, ["no_deadline"]),
        ("Action: Pay rent due 2026-05-01", "Pay rent", "2026-05-01", []),
        ("Task: Review notes on 2026-02-20", "Review notes", "2026-02-20", []),
        ("TODO: Book tickets by 03/04/2026", "Book tickets", None, ["ambiguous_date"]),
        (
            "Task: Submit report by 2027-01-10 or 2027-01-15",
            "Submit report",
            None,
            ["ambiguous_date"],
        ),
        ("Task: Prepare slides, deadline 03/04/2026", "Prepare slides", None, ["ambiguous_date"]),
        ("Action: Email Sam", "Email Sam", None, ["no_deadline"]),
        ("Task: Finish draft by 2026-11-30", "Finish draft", "2026-11-30", []),
        ("TODO: Bring the form", "Bring the form", None, ["no_deadline"]),
        ("Action: Renew passport by 2027-01-15", "Renew passport", "2027-01-15", []),
        ("The meeting is on 2026-04-03.", None, None, []),
        ("Biology lab report is due 15 January 2027", "Biology lab report", "2027-01-15", []),
        ("Biology lab report is due 16 January 2027", "Biology lab report", "2027-01-16", []),
        ("Submit history essay by March 4, 2027", "Submit history essay", "2027-03-04", []),
        ("Chemistry assignment deadline: 2027-03-10", "Chemistry assignment", "2027-03-10", []),
        ("Math quiz on 20 February 2027", "Math quiz", "2027-02-20", []),
        ("Final exam: 2027-06-02", "Final exam", "2027-06-02", []),
        ("Physics assignment is due 03/04/2026", "Physics assignment", None, ["ambiguous_date"]),
        ("Submit lab notes by 2027-02-30", "Submit lab notes", None, ["no_deadline"]),
        ("Literature essay deadline is not stated", "Literature essay", None, ["no_deadline"]),
        ("Remember the 2026-04-03 meeting", None, None, []),
    ]
    invented_dates = []
    for text, title, due, flags in cases:
        candidates = extract(text)
        if title is None:
            assert candidates == []
            continue
        assert len(candidates) == 1
        candidate = candidates[0]
        payload = candidate["payload"]
        assert candidate["type"] == "task"
        assert payload["title"] == title
        assert payload["due_at"] == due
        assert payload["flags"] == flags
        assert payload["source_item_id"] == SOURCE_ID
        assert candidate["locator"] == LOCATOR
        assert payload["source_locator"] == LOCATOR
        assert candidate["evidence_text"] in text
        assert payload["due_evidence"] in text if due else payload["due_evidence"] is None
        assert payload["extracted_by"] == "rule"
        if due and payload["due_evidence"] not in text:
            invented_dates.append(due)
    assert not invented_dates


def test_ambiguous_numeric_date_is_never_guessed():
    candidate = extract("Task: File taxes by 03/04/2026")[0]
    assert candidate["payload"]["due_at"] is None
    assert candidate["payload"]["due_precision"] == "none"
    assert candidate["payload"]["flags"] == ["ambiguous_date"]


def test_dates_without_a_task_are_not_candidates():
    assert extract("The deadline is 2026-04-03.") == []
