"""Availability on one local calendar date, expressed in minutes after midnight."""

from collections.abc import Iterable

type Interval = tuple[int, int]


def _merge(intervals: Iterable[Interval]) -> list[Interval]:
    merged: list[Interval] = []
    for start, end in sorted(intervals):
        if not 0 <= start < end <= 1440:
            raise ValueError("Expected a non-empty interval within one local day")
        if merged and start <= merged[-1][1]:
            merged[-1] = merged[-1][0], max(end, merged[-1][1])
        else:
            merged.append((start, end))
    return merged


def free_slots(
    available: Iterable[Interval],
    busy: Iterable[Interval],
    *,
    unavailable: bool = False,
    extra_available: bool = False,
) -> list[Interval]:
    """Return half-open windows. A day off and fixed commitments take precedence."""
    if unavailable:
        return []
    windows = _merge([(0, 1440)] if extra_available else available)
    blocks = _merge(busy)
    result: list[Interval] = []
    for start, end in windows:
        cursor = start
        for busy_start, busy_end in blocks:
            if busy_start >= end:
                break
            if busy_end <= cursor:
                continue
            if cursor < busy_start:
                result.append((cursor, busy_start))
            cursor = max(cursor, busy_end)
            if cursor >= end:
                break
        if cursor < end:
            result.append((cursor, end))
    return result
