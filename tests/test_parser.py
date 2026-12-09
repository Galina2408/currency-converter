"""Unit tests for converter.parser using canonical data-model field rules."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from converter.models import CurrencyRate, EmptyRatesError, InvalidResponseError, RatesSnapshot
from converter.parser import parse_rates_xml


VALID_XML_BYTES = """<?xml version="1.0" encoding="utf-8"?>
<ValCurs Date="09.12.2026" name="Official exchange rate">
    <Valute ID="44">
        <NumCode>840</NumCode>
        <CharCode>usd</CharCode>
        <Nominal>1</Nominal>
        <Name>US Dollar</Name>
        <Value>18,1234</Value>
    </Valute>
    <Valute ID="47">
        <NumCode>978</NumCode>
        <CharCode>EUR</CharCode>
        <Nominal>1</Nominal>
        <Name>Euro</Name>
        <Value>19.4520</Value>
    </Valute>
    <Valute ID="27">
        <NumCode>392</NumCode>
        <CharCode>JPY</CharCode>
        <Nominal>100</Nominal>
        <Name>Japanese Yen</Name>
        <Value>11,9300</Value>
    </Valute>
</ValCurs>
""".encode("utf-8")


def test_parse_valid_xml_comma_and_dot_decimals_and_nominal_normalization() -> None:
    snapshot = parse_rates_xml(VALID_XML_BYTES)

    assert isinstance(snapshot, RatesSnapshot)
    assert snapshot.date == date(2026, 12, 9)
    assert set(snapshot.rates.keys()) == {"USD", "EUR", "JPY"}

    usd = snapshot.rates["USD"]
    assert usd == CurrencyRate(code="USD", name="US Dollar", rate_per_unit=Decimal("18.1234"))

    eur = snapshot.rates["EUR"]
    assert eur == CurrencyRate(code="EUR", name="Euro", rate_per_unit=Decimal("19.4520"))

    jpy = snapshot.rates["JPY"]
    assert jpy.code == "JPY"
    assert jpy.name == "Japanese Yen"
    assert jpy.rate_per_unit == Decimal("11.9300") / Decimal("100")
    assert jpy.rate_per_unit == Decimal("0.1193")


def test_parse_valid_xml_from_string() -> None:
    xml_text = """<ValCurs Date="01.02.2026">
        <Valute>
            <CharCode>RON</CharCode>
            <Nominal>10</Nominal>
            <Name>Romanian Leu</Name>
            <Value>39,50</Value>
        </Valute>
    </ValCurs>"""

    snapshot = parse_rates_xml(xml_text)

    assert snapshot.date == date(2026, 2, 1)
    assert snapshot.rates["RON"].rate_per_unit == Decimal("3.95")


@pytest.mark.parametrize(
    "empty_xml",
    [
        b'<ValCurs Date="09.12.2026"></ValCurs>',
        '<ValCurs Date="09.12.2026" />',
    ],
)
def test_parse_empty_valcurs_raises_empty_rates_error(empty_xml: bytes | str) -> None:
    with pytest.raises(EmptyRatesError):
        parse_rates_xml(empty_xml)


@pytest.mark.parametrize(
    "payload",
    [
        b"",
        b"   \n\t  ",
        "",
        "   ",
        None,
        123,
        b"not xml at all",
        b"<ValCurs Date='09.12.2026'><Valute>",
        b"<Rates Date='09.12.2026'><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>18.0</Value></Valute></Rates>",
        b"<ValCurs><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>18.0</Value></Valute></ValCurs>",
        b"<ValCurs Date='2026-12-09'><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>18.0</Value></Valute></ValCurs>",
        b"<ValCurs Date='31.02.2026'><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>18.0</Value></Valute></ValCurs>",
        b"<ValCurs Date='09.12.2026'><Unexpected>data</Unexpected></ValCurs>",
        b"<ValCurs Date='09.12.2026'><Valute><Nominal>1</Nominal><Name>US Dollar</Name><Value>18.0</Value></Valute></ValCurs>",
        b"<ValCurs Date='09.12.2026'><Valute><CharCode> </CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>18.0</Value></Valute></ValCurs>",
        b"<ValCurs Date='09.12.2026'><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Name></Name><Value>18.0</Value></Valute></ValCurs>",
        b"<ValCurs Date='09.12.2026'><Valute><CharCode>USD</CharCode><Nominal>0</Nominal><Name>US Dollar</Name><Value>18.0</Value></Valute></ValCurs>",
        b"<ValCurs Date='09.12.2026'><Valute><CharCode>USD</CharCode><Nominal>-10</Nominal><Name>US Dollar</Name><Value>18.0</Value></Valute></ValCurs>",
        b"<ValCurs Date='09.12.2026'><Valute><CharCode>USD</CharCode><Nominal>1.5</Nominal><Name>US Dollar</Name><Value>18.0</Value></Valute></ValCurs>",
        b"<ValCurs Date='09.12.2026'><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>0</Value></Valute></ValCurs>",
        b"<ValCurs Date='09.12.2026'><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>-18.0</Value></Valute></ValCurs>",
        b"<ValCurs Date='09.12.2026'><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>NaN</Value></Valute></ValCurs>",
        b"<ValCurs Date='09.12.2026'><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>abc</Value></Valute></ValCurs>",
        b"""<ValCurs Date='09.12.2026'>
            <Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>18.0</Value></Valute>
            <Valute><CharCode>usd</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>18.1</Value></Valute>
        </ValCurs>""",
    ],
)
def test_parse_malformed_or_invalid_responses_raise_invalid_response_error(payload: object) -> None:
    with pytest.raises(InvalidResponseError):
        parse_rates_xml(payload)  # type: ignore[arg-type]
