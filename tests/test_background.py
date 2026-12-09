"""Background loader: runs loads off the GUI thread and drops stale results."""

from __future__ import annotations

from datetime import date
from typing import Callable

from converter.background import LatestOnlyLoader
from converter.models import RateLoadOutcome, RateLoadStatus

D1 = date(2026, 12, 8)
D2 = date(2026, 12, 9)


def _outcome(message: str) -> RateLoadOutcome:
    return RateLoadOutcome(snapshot=None, status=RateLoadStatus.NO_DATA, message=message)


class DeferredSpawn:
    """Collects work instead of starting threads, so tests control execution order."""

    def __init__(self) -> None:
        self.jobs: list[Callable[[], None]] = []

    def __call__(self, work: Callable[[], None]) -> None:
        self.jobs.append(work)

    def run_all(self) -> None:
        for job in self.jobs:
            job()
        self.jobs.clear()


def test_result_of_latest_request_is_delivered() -> None:
    spawn = DeferredSpawn()
    loader = LatestOnlyLoader(lambda d: _outcome(d.isoformat()), spawn=spawn)

    generation = loader.start(D2)
    spawn.run_all()

    assert loader.drain() == [(generation, D2, _outcome("2026-12-09"))]
    assert loader.has_pending() is False


def test_stale_result_of_older_request_is_dropped() -> None:
    spawn = DeferredSpawn()
    loader = LatestOnlyLoader(lambda d: _outcome(d.isoformat()), spawn=spawn)

    old = loader.start(D1)
    new = loader.start(D2)
    spawn.run_all()  # the old request finishes too, but must be ignored

    results = loader.drain()
    assert [r[0] for r in results] == [new]
    assert loader.is_current(old) is False
    assert loader.is_current(new) is True


def test_exception_in_worker_becomes_error_outcome_instead_of_crash() -> None:
    spawn = DeferredSpawn()

    def broken(_d: date) -> RateLoadOutcome:
        raise RuntimeError("boom")

    loader = LatestOnlyLoader(broken, spawn=spawn)
    loader.start(D2)
    spawn.run_all()

    (_, _, outcome), = loader.drain()
    assert outcome.status == RateLoadStatus.NETWORK_ERROR
    assert "boom" in (outcome.message or "")


def test_default_spawn_uses_real_thread() -> None:
    loader = LatestOnlyLoader(lambda d: _outcome("ok"))
    loader.start(D2)
    for _ in range(200):
        results = loader.drain()
        if results:
            break
        import time
        time.sleep(0.01)
    assert results and results[0][2].message == "ok"
