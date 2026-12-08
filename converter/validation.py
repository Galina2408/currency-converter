"""Input parsing and validation with Russian error messages."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re
from typing import Iterable, Optional

from converter.models import ValidationError

_AMOUNT_PATTERN = re.compile(r"^[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)$")
_DATE_PATTERN = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")


def parse_amount(raw_amount: str) -> Decimal:
    """Parse a positive finite decimal amount accepting comma or dot separator."""
    if not isinstance(raw_amount, str):
        raise ValidationError("Введите сумму для конвертации.")
    text = raw_amount.strip()
    if not text:
        raise ValidationError("Введите сумму для конвертации.")

    if not _AMOUNT_PATTERN.fullmatch(text):
        raise ValidationError(
            "Некорректная сумма. Введите положительное число (разделитель — точка или запятая)."
        )

    normalized = text.replace(",", ".")
    try:
        value = Decimal(normalized)
    except InvalidOperation as exc:
        raise ValidationError("Некорректное числовое значение суммы.") from exc

    if not value.is_finite():
        raise ValidationError("Сумма должна быть конечным числом.")
    if value <= 0:
        raise ValidationError("Сумма должна быть больше нуля.")

    return value


def parse_rate_date(raw_date: str, today: Optional[date] = None) -> date:
    """Parse a DD.MM.YYYY date that is today or earlier."""
    if not isinstance(raw_date, str):
        raise ValidationError("Введите дату курса в формате ДД.ММ.ГГГГ.")
    text = raw_date.strip()
    if not text:
        raise ValidationError("Введите дату курса в формате ДД.ММ.ГГГГ.")

    if not _DATE_PATTERN.fullmatch(text):
        raise ValidationError("Неверный формат даты. Используйте ДД.ММ.ГГГГ.")

    try:
        parsed_date = datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError as exc:
        raise ValidationError("Указана несуществующая дата. Используйте ДД.ММ.ГГГГ.") from exc

    reference_today = today if today is not None else date.today()
    if parsed_date > reference_today:
        raise ValidationError("Дата курса не может быть позже сегодняшнего дня.")

    return parsed_date


def validate_currency_selection(
    from_code: str,
    to_code: str,
    available_codes: Iterable[str],
) -> tuple[str, str]:
    """Ensure both currency codes are selected and present in ``available_codes``."""
    available = {code.strip().upper() for code in available_codes}
    src = from_code.strip().upper() if isinstance(from_code, str) else ""
    dst = to_code.strip().upper() if isinstance(to_code, str) else ""

    if not src:
        raise ValidationError("Выберите исходную валюту.")
    if not dst:
        raise ValidationError("Выберите целевую валюту.")
    if src not in available:
        raise ValidationError(f"Валюта {src} недоступна в текущем списке курсов.")
    if dst not in available:
        raise ValidationError(f"Валюта {dst} недоступна в текущем списке курсов.")
    return src, dst
