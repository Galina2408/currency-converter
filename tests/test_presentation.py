"""GUI presentation logic, tested without Tkinter."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from converter.models import ConversionResult, RateLoadOutcome, RateLoadStatus, RateSource
from converter.presentation import can_convert, fallback_message, format_result, restore_selection

DAY = date(2026, 12, 9)


@pytest.mark.parametrize(
    ("amount", "src", "dst", "loading", "expected"),
    [
        ("100", "USD — US Dollar", "MDL — Молдавский лей", False, True),
        ("", "USD — US Dollar", "MDL — Молдавский лей", False, False),
        ("   ", "USD — US Dollar", "MDL — Молдавский лей", False, False),
        ("100", "", "MDL — Молдавский лей", False, False),
        ("100", "USD — US Dollar", "", False, False),
        ("100", "USD — US Dollar", "MDL — Молдавский лей", True, False),
    ],
)
def test_convert_button_enabled_only_when_required_fields_filled(amount, src, dst, loading, expected) -> None:
    assert can_convert(amount, src, dst, loading) is expected


def test_format_result_lines() -> None:
    result = ConversionResult(
        amount=Decimal("1858.43"),
        effective_rate=Decimal("18.5843"),
        from_code="USD",
        to_code="MDL",
        rate_date=DAY,
        source=RateSource.BNM,
        note=None,
    )
    view = format_result(Decimal("100"), result)

    assert view.amount_line == "100.00 USD = 1858.43 MDL"
    assert view.rate_line == "1 USD = 18.5843 MDL"
    assert view.date_line == "Дата курса: 09.12.2026"
    assert view.source_line == f"Источник: {RateSource.BNM.value}"
    assert view.note == ""


@pytest.mark.parametrize(
    ("status", "shown"),
    [
        (RateLoadStatus.PREVIOUS_BUSINESS_DAY, True),
        (RateLoadStatus.CACHE, True),
        (RateLoadStatus.FRESH, False),
    ],
)
def test_fallback_message_only_for_previous_day_or_cache(status, shown) -> None:
    outcome = RateLoadOutcome(snapshot=None, status=status, message="Курс за другую дату")
    assert (fallback_message(outcome) == "Курс за другую дату") is shown


def test_fallback_message_without_outcome_is_empty() -> None:
    assert fallback_message(None) == ""


def test_restore_selection_keeps_available_currencies() -> None:
    labels = {"USD": "USD — US Dollar", "MDL": "MDL — Молдавский лей"}
    view = restore_selection("USD", "MDL", labels, DAY)
    assert (view.from_label, view.to_label, view.error) == ("USD — US Dollar", "MDL — Молдавский лей", "")


def test_restore_selection_reports_missing_currency() -> None:
    view = restore_selection("XYZ", "MDL", {"MDL": "MDL — Молдавский лей"}, DAY)
    assert view.from_label == ""
    assert view.to_label == "MDL — Молдавский лей"
    assert "XYZ" in view.error and "09.12.2026" in view.error


def test_restore_selection_with_nothing_selected() -> None:
    view = restore_selection("", "", {"MDL": "MDL — Молдавский лей"}, DAY)
    assert (view.from_label, view.to_label, view.error) == ("", "", "")
