"""Abstractions (ports) the rates service depends on.

SOLID / Dependency Inversion: ``RatesService`` depends on these protocols,
not on the concrete ``BnmClient`` / ``RatesCache`` classes. Any object with the
same methods (a different bank, an in-memory cache, a test fake) can be plugged in
without changing the service.
"""

from __future__ import annotations

from datetime import date
from typing import Callable, Optional, Protocol

from converter.models import ConversionRequest, ConversionResult, RateLoadOutcome, RatesSnapshot


class RatesSource(Protocol):
    """Anything that can return raw rate data for a date (BNM, another bank, a fake)."""

    def fetch_xml(self, target_date: date) -> bytes:
        """Return the raw payload for ``target_date`` or raise ``NetworkError``."""
        ...


class SnapshotStore(Protocol):
    """Persistent storage for the last successful snapshot."""

    def save(self, snapshot: RatesSnapshot) -> object:
        """Persist ``snapshot``."""
        ...

    def inspect(self) -> tuple[Optional[RatesSnapshot], bool]:
        """Return ``(snapshot, is_invalid)``."""
        ...


# Open/Closed: the payload format is a pluggable strategy, not hard-coded in the service.
RatesParser = Callable[[bytes], RatesSnapshot]


class RatesUseCases(Protocol):
    """What the GUI needs from the business layer (implemented by ``RatesService``).

    Dependency Inversion for the GUI: the window/controller depend on this contract,
    not on the concrete ``RatesService`` class.
    """

    def load_rates(self, requested_date: date) -> RateLoadOutcome:
        ...

    def accept_cache_offer(self, outcome: RateLoadOutcome) -> RateLoadOutcome:
        ...

    def decline_cache_offer(self, outcome: RateLoadOutcome) -> RateLoadOutcome:
        ...

    def convert(self, request: ConversionRequest, outcome: RateLoadOutcome) -> ConversionResult:
        ...
