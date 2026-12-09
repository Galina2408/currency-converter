"""SOLID checks for RatesService: it works with any objects that follow the protocols."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

import pytest

from converter.models import (
    ConversionRequest,
    CurrencyRate,
    NetworkError,
    RateLoadOutcome,
    RateLoadStatus,
    RateSource,
    RatesSnapshot,
)
from converter.rates_service import RatesService

DAY = date(2026, 12, 9)


def _snapshot(day: date = DAY) -> RatesSnapshot:
    return RatesSnapshot(
        date=day,
        rates={"USD": CurrencyRate(code="USD", name="US Dollar", rate_per_unit=Decimal("18.5"))},
    )


class InMemoryStore:
    """Not a RatesCache subclass: proves the service depends on the protocol only (D, L)."""

    def __init__(self, snapshot: Optional[RatesSnapshot] = None) -> None:
        self.snapshot = snapshot
        self.saved: list[RatesSnapshot] = []

    def save(self, snapshot: RatesSnapshot) -> None:
        self.saved.append(snapshot)
        self.snapshot = snapshot

    def inspect(self) -> tuple[Optional[RatesSnapshot], bool]:
        return self.snapshot, False


class StaticSource:
    """Not a BnmClient subclass: returns a fixed payload."""

    def __init__(self, payload: bytes = b"", offline: bool = False) -> None:
        self.payload = payload
        self.offline = offline

    def fetch_xml(self, target_date: date) -> bytes:
        if self.offline:
            raise NetworkError("offline")
        return self.payload


def test_service_requires_injected_dependencies() -> None:
    # Dependency Inversion: the service no longer creates BnmClient/RatesCache itself.
    with pytest.raises(TypeError):
        RatesService()  # type: ignore[call-arg]


def test_service_works_with_custom_source_store_and_parser() -> None:
    # Open/Closed: a new payload format is supported by injecting a parser,
    # without changing RatesService code.
    store = InMemoryStore()
    service = RatesService(
        client=StaticSource(b"USD;18.5"),
        cache=store,
        parser=lambda payload: _snapshot(),
    )

    outcome = service.load_rates(DAY)

    assert outcome.status == RateLoadStatus.FRESH
    assert outcome.source == RateSource.BNM
    assert store.saved == [_snapshot()]


def test_in_memory_store_is_used_when_offline() -> None:
    service = RatesService(client=StaticSource(offline=True), cache=InMemoryStore(_snapshot()))

    offer = service.load_rates(DAY)
    accepted = service.accept_cache_offer(offer)
    result = service.convert(
        ConversionRequest(amount=Decimal("100"), from_code="USD", to_code="MDL", requested_date=DAY),
        accepted,
    )

    assert offer.status == RateLoadStatus.CACHE_OFFER
    assert accepted.source == RateSource.CACHE
    assert result.amount == Decimal("1850.00")


def test_accept_cache_offer_rejects_outcome_that_is_not_an_offer() -> None:
    service = RatesService(client=StaticSource(offline=True), cache=InMemoryStore())
    fresh = RateLoadOutcome(snapshot=_snapshot(), status=RateLoadStatus.FRESH, source=RateSource.BNM)

    with pytest.raises(ValueError):
        service.accept_cache_offer(fresh)
