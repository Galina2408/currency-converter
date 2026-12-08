"""Currency conversion calculations and display formatting helpers."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from converter.models import (
    ConversionError,
    ConversionResult,
    MDL_CODE,
    MDL_NAME,
    RateSource,
    RatesSnapshot,
    SAME_CURRENCY_NOTE,
    ValidationError,
)

AMOUNT_QUANTIZE = Decimal("0.01")
RATE_QUANTIZE = Decimal("0.0001")


def round_amount(value: Decimal) -> Decimal:
    """Round a monetary amount to two decimal places using ROUND_HALF_UP."""
    return value.quantize(AMOUNT_QUANTIZE, rounding=ROUND_HALF_UP)


def round_rate(value: Decimal) -> Decimal:
    """Round an effective exchange rate to four decimal places using ROUND_HALF_UP."""
    return value.quantize(RATE_QUANTIZE, rounding=ROUND_HALF_UP)


def format_amount(value: Decimal) -> str:
    """Format a monetary amount rounded to two decimal places."""
    return f"{round_amount(value):.2f}"


def format_rate(value: Decimal) -> str:
    """Format an effective exchange rate rounded to four decimal places."""
    return f"{round_rate(value):.4f}"


def format_currency_option(code: str, name: str) -> str:
    """Format a currency option for UI selectors as ``CODE — Name``."""
    return f"{code} — {name}"


def list_currency_options(snapshot: RatesSnapshot) -> list[tuple[str, str]]:
    """Return ``(code, display_label)`` pairs for MDL and every currency in ``snapshot``."""
    options: list[tuple[str, str]] = [(MDL_CODE, format_currency_option(MDL_CODE, MDL_NAME))]
    for rate in sorted(snapshot.rates.values(), key=lambda item: item.code):
        if rate.code == MDL_CODE:
            continue
        options.append((rate.code, format_currency_option(rate.code, rate.name)))
    return options


def get_rate_per_unit(code: str, snapshot: RatesSnapshot) -> Decimal:
    """Resolve the MDL rate per one unit for ``code`` within ``snapshot``."""
    normalized = code.strip().upper()
    if normalized == MDL_CODE:
        return Decimal("1")
    rate = snapshot.rates.get(normalized)
    if rate is None:
        raise ConversionError(
            f"Валюта {normalized} отсутствует в курсе за {snapshot.date.strftime('%d.%m.%Y')}."
        )
    return rate.rate_per_unit


def convert_amount(
    amount: Decimal,
    from_code: str,
    to_code: str,
    snapshot: RatesSnapshot,
    source: RateSource,
) -> ConversionResult:
    """Convert ``amount`` from ``from_code`` to ``to_code`` via MDL."""
    if not isinstance(amount, Decimal) or not amount.is_finite() or amount <= 0:
        raise ValidationError("Сумма для конвертации должна быть положительным числом.")

    src = from_code.strip().upper()
    dst = to_code.strip().upper()
    if not src or not dst:
        raise ValidationError("Выберите исходную и целевую валюты.")

    from_rate = get_rate_per_unit(src, snapshot)
    to_rate = get_rate_per_unit(dst, snapshot)

    if src == dst:
        return ConversionResult(
            amount=amount,
            effective_rate=Decimal("1"),
            from_code=src,
            to_code=dst,
            rate_date=snapshot.date,
            source=source,
            note=SAME_CURRENCY_NOTE,
        )

    effective_rate = from_rate / to_rate
    converted_amount = amount * from_rate / to_rate
    return ConversionResult(
        amount=converted_amount,
        effective_rate=effective_rate,
        from_code=src,
        to_code=dst,
        rate_date=snapshot.date,
        source=source,
        note=None,
    )
