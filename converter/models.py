"""Domain records, enums, constants, and exceptions for the BNM converter."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Mapping, Optional

MDL_CODE = "MDL"
MDL_NAME = "Молдавский лей"
SAME_CURRENCY_NOTE = "Валюты совпадают"


class ConverterError(Exception):
    """Base exception for all converter domain errors."""


class NetworkError(ConverterError):
    """Raised when a network, protocol, or timeout failure occurs."""


class EmptyRatesError(ConverterError):
    """Raised when BNM returns a valid ValCurs document with no Valute entries."""


class InvalidResponseError(ConverterError):
    """Raised when BNM XML or response fields are malformed or invalid."""


class ValidationError(ConverterError):
    """Raised when user-supplied amount, date, or currency selection is invalid."""


class ConversionError(ConverterError):
    """Raised when a conversion cannot be performed with the active snapshot."""


class RateSource(str, Enum):
    """Authoritative or offline source labels required by the UI contract."""

    BNM = "Национальный банк Молдовы, bnm.md"
    CACHE = "Локальный кэш"


class RateLoadStatus(str, Enum):
    """Outcome state of loading exchange rates for a requested date."""

    FRESH = "fresh"
    PREVIOUS_BUSINESS_DAY = "previous_business_day"
    CACHE_OFFER = "cache_offer"
    CACHE = "cache"
    NO_DATA = "no_data"
    NETWORK_ERROR = "network_error"


@dataclass(frozen=True)
class PublishedQuote:
    """Raw currency quote parsed from a BNM Valute element."""

    code: str
    name: str
    nominal: int
    value: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or not self.code.strip():
            raise ValueError("PublishedQuote.code must be a non-empty string.")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("PublishedQuote.name must be a non-empty string.")
        if not isinstance(self.nominal, int) or isinstance(self.nominal, bool) or self.nominal <= 0:
            raise ValueError("PublishedQuote.nominal must be a positive integer.")
        if not isinstance(self.value, Decimal) or not self.value.is_finite() or self.value <= 0:
            raise ValueError("PublishedQuote.value must be a positive finite Decimal.")

    @property
    def rate_per_unit(self) -> Decimal:
        """Return the normalized MDL rate per single unit of the currency."""
        return self.value / Decimal(self.nominal)


@dataclass(frozen=True)
class CurrencyRate:
    """Normalized currency rate quoted against MDL."""

    code: str
    name: str
    rate_per_unit: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or not self.code.strip():
            raise ValueError("CurrencyRate.code must be a non-empty string.")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("CurrencyRate.name must be a non-empty string.")
        if (
            not isinstance(self.rate_per_unit, Decimal)
            or not self.rate_per_unit.is_finite()
            or self.rate_per_unit <= 0
        ):
            raise ValueError("CurrencyRate.rate_per_unit must be a positive finite Decimal.")


@dataclass(frozen=True)
class RatesSnapshot:
    """Validated BNM exchange-rate snapshot for an actual published date."""

    date: date
    rates: Mapping[str, CurrencyRate]

    def __post_init__(self) -> None:
        if not isinstance(self.date, date):
            raise ValueError("RatesSnapshot.date must be a datetime.date instance.")
        if not self.rates:
            raise ValueError("RatesSnapshot.rates must contain at least one currency.")
        for code, rate in self.rates.items():
            if code != rate.code:
                raise ValueError(f"Snapshot key '{code}' does not match rate.code '{rate.code}'.")


@dataclass(frozen=True)
class RateLoadOutcome:
    """Result of attempting to load rates for a requested date."""

    snapshot: Optional[RatesSnapshot]
    status: RateLoadStatus
    source: Optional[RateSource] = None
    message: Optional[str] = None

    @property
    def is_usable(self) -> bool:
        """Return True when the outcome carries an active snapshot usable for conversion."""
        return (
            self.snapshot is not None
            and self.source is not None
            and self.status
            in (
                RateLoadStatus.FRESH,
                RateLoadStatus.PREVIOUS_BUSINESS_DAY,
                RateLoadStatus.CACHE,
            )
        )


@dataclass(frozen=True)
class ConversionRequest:
    """Validated conversion inputs supplied by the user."""

    amount: Decimal
    from_code: str
    to_code: str
    requested_date: date

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal) or not self.amount.is_finite() or self.amount <= 0:
            raise ValueError("ConversionRequest.amount must be a positive finite Decimal.")
        if not isinstance(self.from_code, str) or not self.from_code.strip():
            raise ValueError("ConversionRequest.from_code must be a non-empty string.")
        if not isinstance(self.to_code, str) or not self.to_code.strip():
            raise ValueError("ConversionRequest.to_code must be a non-empty string.")
        if not isinstance(self.requested_date, date):
            raise ValueError("ConversionRequest.requested_date must be a datetime.date instance.")


@dataclass(frozen=True)
class ConversionResult:
    """Calculated conversion output and transparency metadata."""

    amount: Decimal
    effective_rate: Decimal
    from_code: str
    to_code: str
    rate_date: date
    source: RateSource
    note: Optional[str] = None
