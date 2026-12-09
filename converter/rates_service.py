"""Rate loading orchestration with bounded fallback, caching, and conversion."""

from __future__ import annotations

from datetime import date, timedelta
from converter.conversion import convert_amount
from converter.models import (
    ConversionError,
    ConversionRequest,
    ConversionResult,
    EmptyRatesError,
    InvalidResponseError,
    NetworkError,
    RateLoadOutcome,
    RateLoadStatus,
    RateSource,
)
from converter.parser import parse_rates_xml
from converter.ports import RatesParser, RatesSource, SnapshotStore

MAX_FALLBACK_DAYS = 10


class RatesService:
    """Coordinates BNM rate fetching, 10-day fallback, offline caching, and conversion."""

    def __init__(
        self,
        client: RatesSource,
        cache: SnapshotStore,
        max_fallback_days: int = MAX_FALLBACK_DAYS,
        parser: RatesParser = parse_rates_xml,
    ) -> None:
        # Dependency Inversion: concrete implementations are injected from outside
        # (see app.main), the service only knows the RatesSource / SnapshotStore protocols.
        self._client = client
        self._cache = cache
        self._parse = parser
        self.max_fallback_days = max_fallback_days

    def load_rates(self, requested_date: date) -> RateLoadOutcome:
        """Load exchange rates for ``requested_date`` or up to ``max_fallback_days`` earlier.

        Empty or malformed responses continue the bounded prior-date search.
        A network failure stops the search and exposes a valid cache as an opt-in offer.
        """
        for offset in range(self.max_fallback_days + 1):
            candidate_date = requested_date - timedelta(days=offset)
            try:
                raw_xml = self._client.fetch_xml(candidate_date)
            except NetworkError:
                return self._handle_network_failure()

            try:
                snapshot = self._parse(raw_xml)
            except (EmptyRatesError, InvalidResponseError):
                continue

            try:
                self._cache.save(snapshot)
            except OSError:
                pass

            if offset == 0 and snapshot.date == requested_date:
                return RateLoadOutcome(
                    snapshot=snapshot,
                    status=RateLoadStatus.FRESH,
                    source=RateSource.BNM,
                    message=None,
                )

            req_str = requested_date.strftime("%d.%m.%Y")
            act_str = snapshot.date.strftime("%d.%m.%Y")
            return RateLoadOutcome(
                snapshot=snapshot,
                status=RateLoadStatus.PREVIOUS_BUSINESS_DAY,
                source=RateSource.BNM,
                message=(
                    f"Курсы на {req_str} недоступны. "
                    f"Используются курсы за {act_str}."
                ),
            )

        req_str = requested_date.strftime("%d.%m.%Y")
        return RateLoadOutcome(
            snapshot=None,
            status=RateLoadStatus.NO_DATA,
            source=None,
            message=(
                f"Курсы валют на {req_str} и за {self.max_fallback_days} "
                "предыдущих календарных дней не найдены."
            ),
        )

    def _handle_network_failure(self) -> RateLoadOutcome:
        """Inspect local cache after a network failure and build offer or error outcome."""
        cached_snapshot, cache_invalid = self._cache.inspect()
        if cached_snapshot is not None:
            cached_str = cached_snapshot.date.strftime("%d.%m.%Y")
            return RateLoadOutcome(
                snapshot=cached_snapshot,
                status=RateLoadStatus.CACHE_OFFER,
                source=None,
                message=(
                    f"Не удалось подключиться к bnm.md. "
                    f"Доступен локальный кэш за {cached_str}. "
                    "Использовать сохраненные курсы?"
                ),
            )

        if cache_invalid:
            message = (
                "Не удалось подключиться к bnm.md (ошибка сети). "
                "Сохраненный локальный кэш поврежден или недоступен."
            )
        else:
            message = (
                "Не удалось подключиться к bnm.md (ошибка сети). "
                "Сохраненный локальный кэш отсутствует."
            )

        return RateLoadOutcome(
            snapshot=None,
            status=RateLoadStatus.NETWORK_ERROR,
            source=None,
            message=message,
        )

    def accept_cache_offer(self, outcome: RateLoadOutcome) -> RateLoadOutcome:
        """Activate a ``cache_offer`` outcome after explicit user confirmation."""
        if outcome.status != RateLoadStatus.CACHE_OFFER or outcome.snapshot is None:
            raise ValueError("Отсутствует предложение локального кэша для подтверждения.")

        cached_str = outcome.snapshot.date.strftime("%d.%m.%Y")
        return RateLoadOutcome(
            snapshot=outcome.snapshot,
            status=RateLoadStatus.CACHE,
            source=RateSource.CACHE,
            message=f"Используются сохраненные курсы из локального кэша за {cached_str}.",
        )

    def decline_cache_offer(self, outcome: RateLoadOutcome) -> RateLoadOutcome:
        """Decline a ``cache_offer`` outcome and return an unavailable-rates outcome."""
        return RateLoadOutcome(
            snapshot=None,
            status=RateLoadStatus.NO_DATA,
            source=None,
            message="Использование локального кэша отклонено. Курсы валют недоступны.",
        )

    def convert(
        self,
        request: ConversionRequest,
        outcome: RateLoadOutcome,
    ) -> ConversionResult:
        """Execute a conversion against a usable ``RateLoadOutcome``."""
        if not outcome.is_usable or outcome.snapshot is None or outcome.source is None:
            raise ConversionError("Нет активного набора курсов для конвертации.")
        return convert_amount(
            amount=request.amount,
            from_code=request.from_code,
            to_code=request.to_code,
            snapshot=outcome.snapshot,
            source=outcome.source,
        )
