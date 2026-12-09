"""Background rate loading, separated from the GUI.

SOLID / Single Responsibility: the window class only shows data; starting worker
threads, the result queue and dropping stale results live here and are unit-tested
without Tkinter.
"""

from __future__ import annotations

from datetime import date
import queue
import threading
from typing import Callable, Optional

from converter.models import RateLoadOutcome, RateLoadStatus

LoadResult = tuple[int, date, RateLoadOutcome]


def _start_daemon_thread(work: Callable[[], None]) -> None:
    threading.Thread(target=work, daemon=True).start()


class LatestOnlyLoader:
    """Runs ``load(date)`` in the background and delivers only the latest request's result."""

    def __init__(
        self,
        load: Callable[[date], RateLoadOutcome],
        spawn: Optional[Callable[[Callable[[], None]], None]] = None,
    ) -> None:
        self._load = load
        self._spawn = spawn if spawn is not None else _start_daemon_thread
        self._results: queue.Queue[LoadResult] = queue.Queue()
        self._generation = 0

    def start(self, target_date: date) -> int:
        """Start loading ``target_date``; any earlier unfinished request becomes stale."""
        self._generation += 1
        generation = self._generation

        def work() -> None:
            try:
                outcome = self._load(target_date)
            except Exception as exc:  # a crash in the worker must not kill the app
                outcome = RateLoadOutcome(
                    snapshot=None,
                    status=RateLoadStatus.NETWORK_ERROR,
                    source=None,
                    message=f"Непредвиденная ошибка при загрузке курсов: {exc}",
                )
            self._results.put((generation, target_date, outcome))

        self._spawn(work)
        return generation

    def is_current(self, generation: int) -> bool:
        """True if ``generation`` is the most recent request."""
        return generation == self._generation

    def drain(self) -> list[LoadResult]:
        """Return finished results of the latest request; stale results are dropped."""
        fresh: list[LoadResult] = []
        while True:
            try:
                item = self._results.get_nowait()
            except queue.Empty:
                break
            if self.is_current(item[0]):
                fresh.append(item)
        return fresh

    def has_pending(self) -> bool:
        return not self._results.empty()
