import pytest

from app.scheduling.availability import free_slots


def test_union_then_subtract_preserves_gaps_and_boundaries():
    windows = [(720, 900), (540, 660), (630, 720), (1000, 1080)]
    blocks = [(1080, 1140), (500, 570), (600, 615), (610, 650), (710, 1010)]
    expected = [(570, 600), (650, 710), (1010, 1080)]
    assert free_slots(windows, blocks) == expected
    assert free_slots(reversed(windows), reversed(blocks)) == expected


def test_full_day_exception_still_respects_fixed_commitments():
    assert free_slots([], [(60, 120)], extra_available=True) == [(0, 60), (120, 1440)]
    assert free_slots([(0, 1440)], [], unavailable=True, extra_available=True) == []


def test_empty_and_fully_blocked_days():
    assert free_slots([], []) == []
    assert free_slots([(60, 90), (120, 150)], [(0, 1440)]) == []


@pytest.mark.parametrize("invalid", [(-1, 10), (10, 10), (100, 90), (1200, 1441)])
def test_rejects_invalid_intervals(invalid):
    with pytest.raises(ValueError):
        free_slots([invalid], [])
