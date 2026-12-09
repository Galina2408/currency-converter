"""Unit tests for converter.validation (amounts, dates, and currency selection)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from converter.models import ValidationError
from converter.validation import parse_amount, parse_rate_date, validate_currency_selection


def _has_cyrillic(text: str) -> bool:
    return any("А" <= ch <= "я" or ch in ("Ё", "ё") for ch in text)


@pytest.mark.parametrize(
    ("raw_amount", "expected"),
    [
        ("100", Decimal("100")),
        ("100.50", Decimal("100.50")),
        ("100,50", Decimal("100.50")),
        ("  42,125  ", Decimal("42.125")),
        ("0.01", Decimal("0.01")),
        ("0,01", Decimal("0.01")),
        (".75", Decimal("0.75")),
        (",75", Decimal("0.75")),
        ("10.", Decimal("10")),
        ("+25,5", Decimal("25.5")),
    ],
)
def test_parse_amount_accepts_dot_and_comma_decimals(raw_amount: str, expected: Decimal) -> None:
    assert parse_amount(raw_amount) == expected


@pytest.mark.parametrize(
    "invalid_amount",
    [
        "",
        "   ",
        "0",
        "0.00",
        "0,0",
        "-1",
        "-10.50",
        "-0,01",
        "abc",
        "12abc",
        "12.34.56",
        "12,34,56",
        "12,34.56",
        "1 000",
        ".",
        ",",
        "NaN",
        "Infinity",
    ],
)
def test_parse_amount_rejects_invalid_and_non_positive_values_in_russian(invalid_amount: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        parse_amount(invalid_amount)
    assert _has_cyrillic(str(exc_info.value))


@pytest.mark.parametrize(
    ("raw_date", "today", "expected"),
    [
        ("09.12.2026", date(2026, 12, 9), date(2026, 12, 9)),
        (" 01.12.2026 ", date(2026, 12, 9), date(2026, 12, 1)),
        ("29.02.2024", date(2026, 12, 9), date(2024, 2, 29)),
    ],
)
def test_parse_rate_date_accepts_today_and_earlier_dd_mm_yyyy(
    raw_date: str,
    today: date,
    expected: date,
) -> None:
    assert parse_rate_date(raw_date, today=today) == expected


@pytest.mark.parametrize(
    "malformed_date",
    [
        "",
        "   ",
        "2026-12-09",
        "9.12.2026",
        "09/12/2026",
        "09.12.26",
        "31.02.2026",
        "29.02.2025",
        "32.01.2026",
        "not-a-date",
    ],
)
def test_parse_rate_date_rejects_malformed_dates_in_russian(malformed_date: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        parse_rate_date(malformed_date, today=date(2026, 12, 9))
    assert _has_cyrillic(str(exc_info.value))


@pytest.mark.parametrize("future_date", ["10.12.2026", "01.01.2027"])
def test_parse_rate_date_rejects_future_dates_in_russian(future_date: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        parse_rate_date(future_date, today=date(2026, 12, 9))
    assert _has_cyrillic(str(exc_info.value))


def test_validate_currency_selection() -> None:
    available = ["MDL", "USD", "EUR"]
    assert validate_currency_selection(" usd ", "mdl", available) == ("USD", "MDL")

    for bad_pair in [("", "MDL"), ("USD", ""), ("GBP", "MDL"), ("USD", "CHF")]:
        with pytest.raises(ValidationError) as exc_info:
            validate_currency_selection(bad_pair[0], bad_pair[1], available)
        assert _has_cyrillic(str(exc_info.value))
