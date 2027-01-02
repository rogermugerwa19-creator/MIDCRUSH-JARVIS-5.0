"""Regression tests for fair background task scheduling and worker bounds."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.tasks.engine import TaskEngine


def test_priority_aging_prevents_low_priority_starvation():
    now = 10_000.0
    old_low = {"id": "old-low", "priority": "low", "created": 9_000.0}
    new_high = {"id": "new-high", "priority": "high", "created": 9_990.0}
    assert TaskEngine._queue_sort_key(old_low, now) < TaskEngine._queue_sort_key(new_high, now)


def test_normal_priority_ages_into_high_priority():
    now = 10_000.0
    aged_normal = {"id": "aged", "priority": "normal", "created": 9_699.0}
    fresh_high = {"id": "fresh", "priority": "high", "created": 9_999.0}
    assert TaskEngine._queue_sort_key(aged_normal, now) < TaskEngine._queue_sort_key(fresh_high, now)


def test_scheduled_and_quota_waiting_time_does_not_age_priority():
    now = 10_000.0
    scheduled_low = {
        "id": "scheduled", "priority": "low", "created": 1_000.0,
        "not_before": 9_900.0,
    }
    fresh_high = {"id": "fresh", "priority": "high", "created": 9_999.0}
    assert TaskEngine._queue_sort_key(fresh_high, now) < TaskEngine._queue_sort_key(scheduled_low, now)

    quota_low = {
        "id": "quota", "priority": "low", "created": 1_000.0,
        "quota_until": 9_900.0,
    }
    assert TaskEngine._queue_sort_key(fresh_high, now) < TaskEngine._queue_sort_key(quota_low, now)


def test_worker_count_is_bounded_even_for_large_configuration():
    with tempfile.TemporaryDirectory() as root:
        engine = TaskEngine(
            Path(root) / "tasks",
            Path(root) / "reports",
            [Path(root) / "agents"],
            max_parallel=500,
            autostart=False,
        )
        assert engine.max_parallel == 4
        engine.shutdown()


def test_worker_count_never_falls_below_one():
    with tempfile.TemporaryDirectory() as root:
        engine = TaskEngine(
            Path(root) / "tasks",
            Path(root) / "reports",
            [Path(root) / "agents"],
            max_parallel=0,
            autostart=False,
        )
        assert engine.max_parallel == 1
        engine.shutdown()


if __name__ == "__main__":
    tests = (
        test_priority_aging_prevents_low_priority_starvation,
        test_normal_priority_ages_into_high_priority,
        test_scheduled_and_quota_waiting_time_does_not_age_priority,
        test_worker_count_is_bounded_even_for_large_configuration,
        test_worker_count_never_falls_below_one,
    )
    for test in tests:
        test()
        print("PASS", test.__name__)
    print("All scheduler reliability tests passed.")
