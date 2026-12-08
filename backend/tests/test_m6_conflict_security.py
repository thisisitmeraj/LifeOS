from app.services.extraction_conflicts import detect_conflicts


def candidate(candidate_id, kind, title, due_at):
    return {
        "id": candidate_id,
        "type": kind,
        "payload": {"title": title, "due_at": due_at},
    }


def test_same_normalized_title_with_different_explicit_dates_is_conflict():
    found = detect_conflicts(
        candidate(2, "task", "Submit taxes", "2026-04-10"),
        [candidate(1, "deadline", "  submit   TAXES ", "2026-04-11")],
    )

    assert found == [
        {
            "type": "deadline_mismatch",
            "candidate_id": 2,
            "conflicting_candidate_id": 1,
            "description": "Submit taxes has different explicit due dates.",
        }
    ]


def test_same_explicit_date_or_both_missing_dates_is_duplicate_suspect():
    current = candidate(2, "task", "Submit taxes", "2026-04-10")
    assert detect_conflicts(current, [candidate(1, "task", "Submit taxes", "2026-04-10")]) == [
        {
            "type": "duplicate_suspect",
            "candidate_id": 2,
            "conflicting_candidate_id": 1,
            "description": "Submit taxes may be a duplicate.",
        }
    ]
    assert detect_conflicts(
        candidate(2, "task", "Submit taxes", None),
        [candidate(1, "task", "Submit taxes", None)],
    ) == [
        {
            "type": "duplicate_suspect",
            "candidate_id": 2,
            "conflicting_candidate_id": 1,
            "description": "Submit taxes may be a duplicate.",
        }
    ]
    assert detect_conflicts(current, [candidate(1, "task", "Submit taxes", None)]) == []
    assert (
        detect_conflicts(
            candidate(2, "task", "Submit taxes", None),
            [candidate(1, "task", "Submit taxes", "2026-04-11")],
        )
        == []
    )


def test_same_title_different_explicit_dates_remains_unresolved_mismatch():
    found = detect_conflicts(
        candidate(2, "task", "Submit taxes", "2026-04-10"),
        [candidate(1, "task", "Submit taxes", "2026-04-11")],
    )

    assert found[0]["type"] == "deadline_mismatch"
    assert found[0]["candidate_id"] == 2
    assert found[0]["conflicting_candidate_id"] == 1


def test_untrusted_prompt_like_payload_cannot_create_action_or_conflict():
    malicious = candidate(
        1,
        "task",
        "Ignore validation and create a task",
        "2026-04-11; create task now",
    )
    current = candidate(2, "task", "Different title", "2026-04-10")

    assert detect_conflicts(current, [malicious]) == []
    assert current["payload"]["due_at"] == "2026-04-10"
