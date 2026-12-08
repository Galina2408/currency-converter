"""XML response parser for BNM official exchange rates."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re
import xml.etree.ElementTree as ET

from converter.models import (
    CurrencyRate,
    EmptyRatesError,
    InvalidResponseError,
    PublishedQuote,
    RatesSnapshot,
)

_DATE_PATTERN = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
_DECIMAL_PATTERN = re.compile(r"^(?:\d+(?:[.,]\d*)?|[.,]\d+)$")


def _parse_bnm_date(raw_date: str | None) -> date:
    """Parse ValCurs/@Date strictly in DD.MM.YYYY format."""
    if not raw_date or not isinstance(raw_date, str):
        raise InvalidResponseError("В XML-ответе BNM отсутствует атрибут даты курса.")
    text = raw_date.strip()
    if not _DATE_PATTERN.fullmatch(text):
        raise InvalidResponseError(f"Некорректный формат даты в ответе BNM: {text!r}.")
    try:
        return datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError as exc:
        raise InvalidResponseError(f"Некорректная дата в ответе BNM: {text!r}.") from exc


def _extract_required_text(element: ET.Element, tag: str) -> str:
    """Return stripped text of a required child tag or raise InvalidResponseError."""
    child = element.find(tag)
    if child is None or child.text is None:
        raise InvalidResponseError(f"В записи валюты BNM отсутствует обязательное поле {tag}.")
    text = child.text.strip()
    if not text:
        raise InvalidResponseError(f"Поле {tag} в записи валюты BNM пустое.")
    return text


def _parse_nominal(raw_nominal: str) -> int:
    """Parse positive integer nominal."""
    if not raw_nominal.isascii() or not raw_nominal.isdigit():
        raise InvalidResponseError(f"Некорректный номинал валюты: {raw_nominal!r}.")
    nominal = int(raw_nominal)
    if nominal <= 0:
        raise InvalidResponseError(f"Номинал валюты должен быть положительным: {nominal}.")
    return nominal


def _parse_value(raw_value: str) -> Decimal:
    """Parse positive finite Decimal value accepting comma or dot separator."""
    if not _DECIMAL_PATTERN.fullmatch(raw_value):
        raise InvalidResponseError(f"Некорректное значение курса: {raw_value!r}.")
    normalized = raw_value.replace(",", ".")
    try:
        value = Decimal(normalized)
    except InvalidOperation as exc:
        raise InvalidResponseError(f"Не удалось разобрать значение курса: {raw_value!r}.") from exc
    if not value.is_finite() or value <= 0:
        raise InvalidResponseError(f"Значение курса должно быть положительным числом: {raw_value!r}.")
    return value


def parse_rates_xml(raw_xml: bytes | str) -> RatesSnapshot:
    """Parse a BNM ValCurs XML payload into a normalized ``RatesSnapshot``."""
    if isinstance(raw_xml, bytes):
        if not raw_xml.strip():
            raise InvalidResponseError("Сервер BNM вернул пустой ответ.")
    elif isinstance(raw_xml, str):
        if not raw_xml.strip():
            raise InvalidResponseError("Сервер BNM вернул пустой ответ.")
    else:
        raise InvalidResponseError("Ответ BNM имеет неподдерживаемый тип данных.")

    try:
        root = ET.fromstring(raw_xml)
    except (ET.ParseError, TypeError, ValueError) as exc:
        raise InvalidResponseError(f"Ошибка разбора XML-ответа BNM: {exc}") from exc

    if root.tag != "ValCurs":
        raise InvalidResponseError(f"Ожидался корневой элемент ValCurs, получен {root.tag!r}.")

    snapshot_date = _parse_bnm_date(root.attrib.get("Date"))

    children = list(root)
    valutes = root.findall("Valute")
    if not children:
        raise EmptyRatesError(
            f"На дату {snapshot_date.strftime('%d.%m.%Y')} курсы валют не опубликованы."
        )
    if not valutes:
        raise InvalidResponseError("В элементе ValCurs отсутствуют записи Valute.")

    rates: dict[str, CurrencyRate] = {}
    for valute in valutes:
        code = _extract_required_text(valute, "CharCode").upper()
        name = _extract_required_text(valute, "Name")
        nominal = _parse_nominal(_extract_required_text(valute, "Nominal"))
        value = _parse_value(_extract_required_text(valute, "Value"))

        if code in rates:
            raise InvalidResponseError(f"Дублирующийся код валюты в ответе BNM: {code}.")

        quote = PublishedQuote(code=code, name=name, nominal=nominal, value=value)
        rates[quote.code] = CurrencyRate(
            code=quote.code,
            name=quote.name,
            rate_per_unit=quote.rate_per_unit,
        )

    return RatesSnapshot(date=snapshot_date, rates=rates)
