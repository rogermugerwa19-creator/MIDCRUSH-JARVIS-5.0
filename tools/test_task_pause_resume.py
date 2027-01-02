"""Regression tests for background task pause/resume checkpoint controls."""
import os
import sys
import threading

# Allow direct execution as `python tools/test_task_pause_resume.py` on Windows CI.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.tasks.engine import ACTIVE, TaskEngine


class FakeStore:
    def __init__(self, status):
        self.task = {"id": "task-1", "status": status, "quota_until": 99.0,
                     "not_before": 88.0, "events": []}

    def get(self, tid):
        return dict(self.task) if tid == self.task["id"] else None

    def update(self, tid, **fields):
        self.task.update(fields)
        return dict(self.task)

    def mutate(self, tid, fn):
        fn(self.task)
        return dict(self.task)


def engine_for(status):
    engine = TaskEngine.__new__(TaskEngine)
    engine.store = FakeStore(status)
    engine._lock = threading.RLock()
    engine._flags = {}
    engine._wake = threading.Event()
    engine.notify = lambda *args: None
    engine._clock = lambda: 1.0
    return engine


def test_queued_task_can_pause_and_resume_without_losing_checkpoint():
    engine = engine_for("queued")
    assert engine.pause("task-1")
    assert engine.store.task["status"] == "paused"
    assert engine.store.task["quota_until"] == 0.0
    assert engine.store.task["not_before"] == 0.0
    assert "paused" in ACTIVE
    assert engine.resume("task-1")
    assert engine.store.task["status"] == "queued"
    assert engine._wake.is_set()


def test_running_task_pause_is_deferred_to_safe_checkpoint():
    engine = engine_for("running")
    flags = {"cancel": False, "finish": False, "halt": False, "pause": False}
    engine._flags["task-1"] = flags
    assert engine.pause("task-1")
    assert flags["pause"] is True
    assert engine.store.task["status"] == "running"


def test_priority_can_be_changed_while_queued_and_is_validated():
    engine = engine_for("queued")
    assert engine.set_priority("task-1", "high")
    assert engine.store.task["priority"] == "high"
    assert not engine.set_priority("task-1", "urgent")
    running = engine_for("running")
    assert not running.set_priority("task-1", "low")


def test_resume_rejects_non_paused_task():
    engine = engine_for("running")
    assert not engine.resume("task-1")


if __name__ == "__main__":
    for test in (test_queued_task_can_pause_and_resume_without_losing_checkpoint,
                 test_running_task_pause_is_deferred_to_safe_checkpoint,
                 test_resume_rejects_non_paused_task,
                 test_priority_can_be_changed_while_queued_and_is_validated):
        test()
        print("PASS", test.__name__)
    print("All pause/resume tests passed.")
