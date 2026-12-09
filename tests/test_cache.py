"""Unit tests for converter.cache persistence and validation using tmp_path."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import json
from pathlib import Path

import pytest

from converter.cache import RatesCache, inspect_cache, load_snapshot, save_snapshot
from converter.models import CurrencyRate, RatesSnapshot


def _sample_snapshot() -> RatesSnapshot:
    return RatesSnapshot(
        date=date(2026, 12, 9),
        rates={
            "USD": CurrencyRate(code="USD", name="US Dollar", rate_per_unit=Decimal("18.123456")),
            "JPY": CurrencyRate(code="JPY", name="Japanese Yen", rate_per_unit=Decimal("0.119300")),
        },
    )


def test_cache_persistence_survives_reload_and_serializes_decimals_as_strings(tmp_path: Path) -> None:
    cache_file = tmp_path / "nested" / "cache.json"
    snapshot = _sample_snapshot()

    writer_cache = RatesCache(cache_path=cache_file)
    saved_path = writer_cache.save(snapshot)
    assert saved_path == cache_file
    assert cache_file.exists()

    raw_json = json.loads(cache_file.read_text(encoding="utf-8"))
    assert raw_json["date"] == "2026-12-09"
    assert isinstance(raw_json["rates"]["USD"]["rate_per_unit"], str)
    assert isinstance(raw_json["rates"]["JPY"]["rate_per_unit"], str)
    assert raw_json["rates"]["USD"]["rate_per_unit"] == "18.123456"

    # Simulate application restart / reload with a fresh RatesCache instance
    reloaded_cache = RatesCache(cache_path=cache_file)
    loaded, is_invalid = reloaded_cache.inspect()

    assert is_invalid is False
    assert loaded == snapshot
    assert reloaded_cache.load() == snapshot


def test_absent_cache_reports_none_and_not_invalid(tmp_path: Path) -> None:
    cache_file = tmp_path / "missing.json"
    snapshot, is_invalid = inspect_cache(cache_file)

    assert snapshot is None
    assert is_invalid is False
    assert load_snapshot(cache_file) is None


@pytest.mark.parametrize(
    "bad_content",
    [
        "{not valid json",
        "[]",
        json.dumps({"date": "09.12.2026", "rates": {"USD": {"code": "USD", "name": "US Dollar", "rate_per_unit": "18.1"}}}),
        json.dumps({"date": "2026-12-09", "rates": {}}),
        json.dumps({"date": "2026-12-09", "rates": {"USD": {"code": "EUR", "name": "US Dollar", "rate_per_unit": "18.1"}}}),
        json.dumps({"date": "2026-12-09", "rates": {"USD": {"code": "USD", "name": "", "rate_per_unit": "18.1"}}}),
        json.dumps({"date": "2026-12-09", "rates": {"USD": {"code": "USD", "name": "US Dollar", "rate_per_unit": 18.1}}}),
        json.dumps({"date": "2026-12-09", "rates": {"USD": {"code": "USD", "name": "US Dollar", "rate_per_unit": "0"}}}),
        json.dumps({"date": "2026-12-09", "rates": {"USD": {"code": "USD", "name": "US Dollar", "rate_per_unit": "-5.2"}}}),
        json.dumps({"date": "2026-12-09", "rates": {"USD": {"code": "USD", "name": "US Dollar", "rate_per_unit": "NaN"}}}),
        json.dumps({"date": "2026-12-09", "rates": {"USD": {"code": "USD", "name": "US Dollar", "rate_per_unit": "abc"}}}),
    ],
)
def test_invalid_cache_payload_returns_none_and_invalid_flag(tmp_path: Path, bad_content: str) -> None:
    cache_file = tmp_path / "cache.json"
    cache_file.write_text(bad_content, encoding="utf-8")

    snapshot, is_invalid = inspect_cache(cache_file)

    assert snapshot is None
    assert is_invalid is True
    assert load_snapshot(cache_file) is None


def test_unreadable_utf8_cache_is_treated_as_invalid(tmp_path: Path) -> None:
    cache_file = tmp_path / "cache.json"
    cache_file.write_bytes(b"\xff\xfe\x00\x00invalid-utf8")

    snapshot, is_invalid = inspect_cache(cache_file)

    assert snapshot is None
    assert is_invalid is True


def test_save_snapshot_overwrites_existing_cache(tmp_path: Path) -> None:
    cache_file = tmp_path / "cache.json"
    first = _sample_snapshot()
    second = RatesSnapshot(
        date=date(2026, 12, 10),
        rates={"EUR": CurrencyRate(code="EUR", name="Euro", rate_per_unit=Decimal("19.5000"))},
    )

    save_snapshot(first, cache_path=cache_file)
    save_snapshot(second, cache_path=cache_file)

    assert load_snapshot(cache_file) == second
