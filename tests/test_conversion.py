"""Table-driven unit tests for converter.conversion and SC-002 / SC-003 bounds."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import itertools

import pytest

from converter.conversion import (
    convert_amount,
    format_amount,
    format_rate,
    list_currency_options,
    round_amount,
)
from converter.models import (
    ConversionError,
    CurrencyRate,
    MDL_CODE,
    MDL_NAME,
    RateSource,
    RatesSnapshot,
    SAME_CURRENCY_NOTE,
    ValidationError,
)


PUBLISHED_QUOTES: dict[str, tuple[str, int, Decimal]] = {
    "USD": ("US Dollar", 1, Decimal("18.1234")),
    "EUR": ("Euro", 1, Decimal("19.4520")),
    "RUB": ("Russian Ruble", 10, Decimal("1.9250")),
    "JPY": ("Japanese Yen", 100, Decimal("11.9300")),
}


def _make_snapshot() -> RatesSnapshot:
    rates = {
        code: CurrencyRate(
            code=code,
            name=name,
            rate_per_unit=value / Decimal(nominal),
        )
        for code, (name, nominal, value) in PUBLISHED_QUOTES.items()
    }
    return RatesSnapshot(date=date(2026, 12, 9), rates=rates)


def _independent_rate_per_unit(code: str) -> Decimal:
    if code == MDL_CODE:
        return Decimal("1")
    _, nominal, value = PUBLISHED_QUOTES[code]
    return value / Decimal(nominal)


ALL_CODES = [MDL_CODE, *PUBLISHED_QUOTES.keys()]
ALL_DISTINCT_PAIRS = [(src, dst) for src, dst in itertools.product(ALL_CODES, ALL_CODES) if src != dst]


@pytest.mark.parametrize("code", PUBLISHED_QUOTES.keys())
@pytest.mark.parametrize("amount", [Decimal("100.00"), Decimal("1234.56")])
def test_mdl_conversions_both_directions(code: str, amount: Decimal) -> None:
    snapshot = _make_snapshot()
    unit_rate = _independent_rate_per_unit(code)

    to_mdl = convert_amount(amount, code, MDL_CODE, snapshot, RateSource.BNM)
    expected_to_mdl = (amount * unit_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert format_amount(to_mdl.amount) == f"{expected_to_mdl:.2f}"
    assert format_rate(to_mdl.effective_rate) == f"{unit_rate.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP):.4f}"
    assert to_mdl.note is None

    from_mdl = convert_amount(amount, MDL_CODE, code, snapshot, RateSource.BNM)
    expected_from_mdl = (amount / unit_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    expected_reverse_rate = (Decimal("1") / unit_rate).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    assert format_amount(from_mdl.amount) == f"{expected_from_mdl:.2f}"
    assert format_rate(from_mdl.effective_rate) == f"{expected_reverse_rate:.4f}"
    assert from_mdl.note is None


@pytest.mark.parametrize(("from_code", "to_code"), ALL_DISTINCT_PAIRS)
@pytest.mark.parametrize("amount", [Decimal("100.00"), Decimal("250.75"), Decimal("1000.00")])
def test_all_currency_pairs_match_independent_calculation_and_sc003_round_trip(
    from_code: str,
    to_code: str,
    amount: Decimal,
) -> None:
    snapshot = _make_snapshot()
    from_rate = _independent_rate_per_unit(from_code)
    to_rate = _independent_rate_per_unit(to_code)

    forward = convert_amount(amount, from_code, to_code, snapshot, RateSource.BNM)
    independent_rate = from_rate / to_rate
    independent_amount = (amount * from_rate / to_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    assert format_amount(forward.amount) == f"{independent_amount:.2f}"
    assert format_rate(forward.effective_rate) == (
        f"{independent_rate.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP):.4f}"
    )
    assert forward.from_code == from_code
    assert forward.to_code == to_code
    assert forward.rate_date == snapshot.date
    assert forward.source == RateSource.BNM
    assert forward.note is None

    displayed_converted = round_amount(forward.amount)
    assert displayed_converted > 0

    reverse = convert_amount(displayed_converted, to_code, from_code, snapshot, RateSource.BNM)
    displayed_round_trip = round_amount(reverse.amount)

    # SC-003: half a cent in original currency + half a cent in converted currency translated back
    half_cent = Decimal("0.005")
    max_error = half_cent + half_cent * reverse.effective_rate
    assert abs(displayed_round_trip - amount) <= max_error


@pytest.mark.parametrize("code", ALL_CODES)
@pytest.mark.parametrize("amount", [Decimal("10.00"), Decimal("42.345"), Decimal("999.99")])
def test_same_currency_conversion_is_identity_with_note(code: str, amount: Decimal) -> None:
    snapshot = _make_snapshot()

    result = convert_amount(amount, code, code, snapshot, RateSource.CACHE)

    assert result.amount == amount
    assert result.effective_rate == Decimal("1")
    assert result.from_code == code
    assert result.to_code == code
    assert result.rate_date == snapshot.date
    assert result.source == RateSource.CACHE
    assert result.note == SAME_CURRENCY_NOTE
    assert "Валюты совпадают" in result.note


def test_list_currency_options_includes_mdl_first_and_formatted_snapshot_currencies() -> None:
    snapshot = _make_snapshot()
    options = list_currency_options(snapshot)

    assert options[0] == (MDL_CODE, f"{MDL_CODE} — {MDL_NAME}")
    assert options[1:] == [
        ("EUR", "EUR — Euro"),
        ("JPY", "JPY — Japanese Yen"),
        ("RUB", "RUB — Russian Ruble"),
        ("USD", "USD — US Dollar"),
    ]


def test_convert_amount_rejects_missing_currency_and_invalid_amounts() -> None:
    snapshot = _make_snapshot()

    with pytest.raises(ConversionError):
        convert_amount(Decimal("10"), "GBP", "MDL", snapshot, RateSource.BNM)

    with pytest.raises(ValidationError):
        convert_amount(Decimal("0"), "USD", "MDL", snapshot, RateSource.BNM)

    with pytest.raises(ValidationError):
        convert_amount(Decimal("-5"), "USD", "MDL", snapshot, RateSource.BNM)

    with pytest.raises(ValidationError):
        convert_amount(Decimal("10"), "", "MDL", snapshot, RateSource.BNM)
