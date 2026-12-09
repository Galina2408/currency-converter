"""Pure presentation logic used by the GUI (no Tkinter imports).

SOLID / Single Responsibility: deciding *what* to show (button state, result text,
restored currency selection) is separated from *how* Tkinter shows it, so it can
be unit-tested.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Mapping, Optional

from converter.conversion import format_amount, format_rate
from converter.models import ConversionResult, RateLoadOutcome, RateLoadStatus


def can_convert(amount_text: str, from_label: str, to_label: str, is_loading: bool) -> bool:
    """The Convert button is enabled only when all required fields are filled."""
    return bool(amount_text.strip() and from_label.strip() and to_label.strip()) and not is_loading


@dataclass(frozen=True)
class ResultView:
    amount_line: str
    rate_line: str
    date_line: str
    source_line: str
    note: str


def format_result(entered_amount: Decimal, result: ConversionResult) -> ResultView:
    """Texts for the result area of the window."""
    return ResultView(
        amount_line=(
            f"{format_amount(entered_amount)} {result.from_code} = "
            f"{format_amount(result.amount)} {result.to_code}"
        ),
        rate_line=f"1 {result.from_code} = {format_rate(result.effective_rate)} {result.to_code}",
        date_line=f"Дата курса: {result.rate_date.strftime('%d.%m.%Y')}",
        source_line=f"Источник: {result.source.value}",
        note=result.note or "",
    )


def fallback_message(outcome: Optional[RateLoadOutcome]) -> str:
    """Warning shown under the result when rates are from a previous day or the cache."""
    if (
        outcome is not None
        and outcome.status in (RateLoadStatus.PREVIOUS_BUSINESS_DAY, RateLoadStatus.CACHE)
        and outcome.message
    ):
        return outcome.message
    return ""


@dataclass(frozen=True)
class SelectionView:
    from_label: str
    to_label: str
    error: str


def restore_selection(
    prev_from_code: str,
    prev_to_code: str,
    code_to_label: Mapping[str, str],
    snapshot_date: date,
) -> SelectionView:
    """Keep previously selected currencies after reloading rates, if they still exist."""
    missing: list[str] = []

    def pick(code: str) -> str:
        if not code:
            return ""
        if code in code_to_label:
            return code_to_label[code]
        missing.append(code)
        return ""

    from_label = pick(prev_from_code)
    to_label = pick(prev_to_code)
    error = ""
    if missing:
        unique_missing = ", ".join(dict.fromkeys(missing))
        error = (
            f"Выбранная валюта ({unique_missing}) отсутствует в курсах за "
            f"{snapshot_date.strftime('%d.%m.%Y')}."
        )
    return SelectionView(from_label, to_label, error)
