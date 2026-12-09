"""Validation built into the domain models."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from converter.models import (
    ConversionRequest,
    CurrencyRate,
    PublishedQuote,
    RateLoadOutcome,
    RateLoadStatus,
    RateSource,
    RatesSnapshot,
)

DAY = date(2026, 12, 9)
USD = CurrencyRate(code="USD", name="US Dollar", rate_per_unit=Decimal("18.5"))


def test_published_quote_normalizes_by_nominal() -> None:
    quote = PublishedQuote(code="RUB", name="Russian Ruble", nominal=10, value=Decimal("2.35"))
    assert quote.rate_per_unit == Decimal("0.235")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"code": "", "name": "X", "nominal": 1, "value": Decimal("1")},
        {"code": "USD", "name": "", "nominal": 1, "value": Decimal("1")},
        {"code": "USD", "name": "X", "nominal": 0, "value": Decimal("1")},
        {"code": "USD", "name": "X", "nominal": True, "value": Decimal("1")},
        {"code": "USD", "name": "X", "nominal": 1, "value": Decimal("0")},
        {"code": "USD", "name": "X", "nominal": 1, "value": Decimal("NaN")},
    ],
)
def test_published_quote_rejects_invalid_data(kwargs) -> None:
    with pytest.raises(ValueError):
        PublishedQuote(**kwargs)


@pytest.mark.parametrize("rate", [Decimal("0"), Decimal("-1"), Decimal("Infinity")])
def test_currency_rate_rejects_non_positive_or_infinite_rate(rate) -> None:
    with pytest.raises(ValueError):
        CurrencyRate(code="USD", name="US Dollar", rate_per_unit=rate)


def test_snapshot_rejects_empty_rates() -> None:
    with pytest.raises(ValueError):
        RatesSnapshot(date=DAY, rates={})


def test_snapshot_rejects_key_that_does_not_match_code() -> None:
    with pytest.raises(ValueError):
        RatesSnapshot(date=DAY, rates={"EUR": USD})


@pytest.mark.parametrize("amount", [Decimal("0"), Decimal("-5"), Decimal("NaN")])
def test_conversion_request_rejects_invalid_amount(amount) -> None:
    with pytest.raises(ValueError):
        ConversionRequest(amount=amount, from_code="USD", to_code="MDL", requested_date=DAY)


@pytest.mark.parametrize(
    ("status", "source", "usable"),
    [
        (RateLoadStatus.FRESH, RateSource.BNM, True),
        (RateLoadStatus.PREVIOUS_BUSINESS_DAY, RateSource.BNM, True),
        (RateLoadStatus.CACHE, RateSource.CACHE, True),
        (RateLoadStatus.CACHE_OFFER, None, False),
        (RateLoadStatus.NO_DATA, None, False),
        (RateLoadStatus.NETWORK_ERROR, None, False),
    ],
)
def test_outcome_is_usable_only_for_active_rates(status, source, usable) -> None:
    snapshot = RatesSnapshot(date=DAY, rates={"USD": USD})
    assert RateLoadOutcome(snapshot=snapshot, status=status, source=source).is_usable is usable
