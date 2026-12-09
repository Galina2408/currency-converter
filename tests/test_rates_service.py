"""Unit tests for converter.rates_service with mocked BNM client and tmp_path cache."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from converter.cache import RatesCache
from converter.models import (
    ConversionError,
    ConversionRequest,
    CurrencyRate,
    NetworkError,
    RateLoadStatus,
    RateSource,
    RatesSnapshot,
)
from converter.rates_service import MAX_FALLBACK_DAYS, RatesService


def _xml_for(snapshot_date: date, usd_value: str = "18,1000") -> bytes:
    d = snapshot_date.strftime("%d.%m.%Y")
    return f"""<?xml version="1.0" encoding="utf-8"?>
<ValCurs Date="{d}">
    <Valute>
        <CharCode>USD</CharCode>
        <Nominal>1</Nominal>
        <Name>US Dollar</Name>
        <Value>{usd_value}</Value>
    </Valute>
</ValCurs>""".encode("utf-8")


class _StubClient:
    def __init__(self, responses: dict[date, bytes | Exception]) -> None:
        self.responses = responses
        self.requested_dates: list[date] = []

    def fetch_xml(self, target_date: date) -> bytes:
        self.requested_dates.append(target_date)
        item = self.responses[target_date]
        if isinstance(item, Exception):
            raise item
        return item


def test_load_rates_fresh_saves_cache(tmp_path: Path) -> None:
    req_date = date(2026, 12, 9)
    cache_file = tmp_path / "cache.json"
    client = _StubClient({req_date: _xml_for(req_date)})
    service = RatesService(client=client, cache=RatesCache(cache_file))

    outcome = service.load_rates(req_date)

    assert outcome.status == RateLoadStatus.FRESH
    assert outcome.source == RateSource.BNM
    assert outcome.message is None
    assert outcome.snapshot is not None
    assert outcome.snapshot.date == req_date
    assert outcome.is_usable is True
    assert client.requested_dates == [req_date]
    assert RatesCache(cache_file).load() == outcome.snapshot


def test_empty_and_malformed_dates_advance_search_up_to_ten_earlier_dates(tmp_path: Path) -> None:
    req_date = date(2026, 12, 15)
    tenth_earlier = req_date - timedelta(days=MAX_FALLBACK_DAYS)
    responses: dict[date, bytes | Exception] = {}
    for offset in range(MAX_FALLBACK_DAYS):
        candidate = req_date - timedelta(days=offset)
        responses[candidate] = (
            f'<ValCurs Date="{candidate.strftime("%d.%m.%Y")}"></ValCurs>'.encode("utf-8")
            if offset % 2 == 0
            else b"<broken"
        )
    responses[tenth_earlier] = _xml_for(tenth_earlier, "18,2500")

    client = _StubClient(responses)
    cache = RatesCache(tmp_path / "cache.json")
    service = RatesService(client=client, cache=cache)

    outcome = service.load_rates(req_date)

    assert len(client.requested_dates) == MAX_FALLBACK_DAYS + 1
    assert client.requested_dates[-1] == tenth_earlier
    assert outcome.status == RateLoadStatus.PREVIOUS_BUSINESS_DAY
    assert outcome.source == RateSource.BNM
    assert outcome.snapshot is not None
    assert outcome.snapshot.date == tenth_earlier
    assert outcome.message is not None and "05.12.2026" in outcome.message
    assert outcome.is_usable is True


def test_exhausted_ten_earlier_date_search_returns_no_data(tmp_path: Path) -> None:
    req_date = date(2026, 12, 15)
    responses: dict[date, bytes | Exception] = {}
    for offset in range(MAX_FALLBACK_DAYS + 2):
        candidate = req_date - timedelta(days=offset)
        if offset <= MAX_FALLBACK_DAYS:
            responses[candidate] = (
                f'<ValCurs Date="{candidate.strftime("%d.%m.%Y")}"/>'.encode("utf-8")
                if offset % 2 == 0
                else b"malformed"
            )
        else:
            # 11th earlier day has valid XML, must NOT be queried
            responses[candidate] = _xml_for(candidate)

    client = _StubClient(responses)
    service = RatesService(client=client, cache=RatesCache(tmp_path / "cache.json"))

    outcome = service.load_rates(req_date)

    assert len(client.requested_dates) == MAX_FALLBACK_DAYS + 1
    assert (req_date - timedelta(days=MAX_FALLBACK_DAYS + 1)) not in client.requested_dates
    assert outcome.status == RateLoadStatus.NO_DATA
    assert outcome.snapshot is None
    assert outcome.source is None
    assert outcome.message is not None
    assert outcome.is_usable is False


def test_network_error_with_valid_cache_returns_offer_and_survives_reload(tmp_path: Path) -> None:
    cache_file = tmp_path / "cache.json"
    saved_date = date(2026, 12, 8)
    online_client = _StubClient({saved_date: _xml_for(saved_date, "18,4000")})
    first_service = RatesService(client=online_client, cache=RatesCache(cache_file))
    first_outcome = first_service.load_rates(saved_date)
    assert first_outcome.status == RateLoadStatus.FRESH

    # Reload service with fresh RatesCache pointing to the same file; network now fails
    req_date = date(2026, 12, 9)
    offline_client = _StubClient({req_date: NetworkError("timeout")})
    reloaded_service = RatesService(client=offline_client, cache=RatesCache(cache_file))

    offer = reloaded_service.load_rates(req_date)

    assert offer.status == RateLoadStatus.CACHE_OFFER
    assert offer.source is None
    assert offer.snapshot is not None
    assert offer.snapshot.date == saved_date
    assert offer.is_usable is False
    assert offer.message is not None and "08.12.2026" in offer.message

    # Unconfirmed offer cannot be used for conversion
    request = ConversionRequest(
        amount=Decimal("10"),
        from_code="USD",
        to_code="MDL",
        requested_date=req_date,
    )
    with pytest.raises(ConversionError):
        reloaded_service.convert(request, offer)

    accepted = reloaded_service.accept_cache_offer(offer)
    assert accepted.status == RateLoadStatus.CACHE
    assert accepted.source == RateSource.CACHE
    assert accepted.snapshot == offer.snapshot
    assert accepted.is_usable is True

    conversion = reloaded_service.convert(request, accepted)
    assert conversion.amount == Decimal("184.0000")
    assert conversion.rate_date == saved_date
    assert conversion.source == RateSource.CACHE

    declined = reloaded_service.decline_cache_offer(offer)
    assert declined.status == RateLoadStatus.NO_DATA
    assert declined.snapshot is None
    assert declined.source is None
    assert declined.is_usable is False


def test_network_error_without_cache_returns_network_error_with_no_snapshot(tmp_path: Path) -> None:
    req_date = date(2026, 12, 9)
    client = _StubClient({req_date: NetworkError("offline")})
    service = RatesService(client=client, cache=RatesCache(tmp_path / "missing.json"))

    outcome = service.load_rates(req_date)

    assert outcome.status == RateLoadStatus.NETWORK_ERROR
    assert outcome.snapshot is None
    assert outcome.source is None
    assert outcome.message is not None
    assert outcome.is_usable is False


def test_network_error_with_corrupt_cache_returns_network_error_with_no_snapshot(tmp_path: Path) -> None:
    req_date = date(2026, 12, 9)
    cache_file = tmp_path / "cache.json"
    cache_file.write_text("{corrupt", encoding="utf-8")
    client = _StubClient({req_date: NetworkError("offline")})
    service = RatesService(client=client, cache=RatesCache(cache_file))

    outcome = service.load_rates(req_date)

    assert outcome.status == RateLoadStatus.NETWORK_ERROR
    assert outcome.snapshot is None
    assert outcome.source is None
    assert outcome.message is not None
    assert "поврежден" in outcome.message
    assert outcome.is_usable is False


def test_network_error_stops_fallback_search_immediately(tmp_path: Path) -> None:
    req_date = date(2026, 12, 10)
    prev_date = date(2026, 12, 9)
    earlier_date = date(2026, 12, 8)
    client = _StubClient(
        {
            req_date: b'<ValCurs Date="10.12.2026"/>',
            prev_date: NetworkError("connection dropped"),
            earlier_date: _xml_for(earlier_date),
        }
    )
    service = RatesService(client=client, cache=RatesCache(tmp_path / "cache.json"))

    outcome = service.load_rates(req_date)

    assert client.requested_dates == [req_date, prev_date]
    assert outcome.status == RateLoadStatus.NETWORK_ERROR
    assert outcome.snapshot is None
