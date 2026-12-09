"""Converter screen controller: state and decisions, without Tkinter.

SOLID:
- S: the window (``app.py``) only draws widgets and forwards events; this class keeps
  the screen state (active rates, loading flags) and decides what to do on each event.
- D: depends on abstractions ``RatesUseCases`` (business layer) and ``ConverterView``
  (any UI), so it is unit-tested with fakes and could drive a different UI.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Callable, Optional, Protocol, Sequence

from converter.background import LatestOnlyLoader
from converter.conversion import list_currency_options
from converter.models import (
    ConversionError,
    ConversionRequest,
    MDL_CODE,
    RateLoadOutcome,
    RateLoadStatus,
    RatesSnapshot,
    ValidationError,
)
from converter.ports import RatesUseCases
from converter.presentation import (
    ResultView,
    can_convert,
    fallback_message,
    format_result,
    restore_selection,
)
from converter.validation import parse_amount, parse_rate_date, validate_currency_selection

NO_DATE = "Дата курса: —"
NO_SOURCE = "Источник: —"


def _fmt(day: date) -> str:
    return day.strftime("%d.%m.%Y")


@dataclass(frozen=True)
class FormInputs:
    """Raw values the user typed/selected."""

    amount: str
    date: str
    from_label: str
    to_label: str


class ConverterView(Protocol):
    """Everything the controller needs from a UI. ``app.py`` implements it with Tkinter."""

    def read_inputs(self) -> FormInputs: ...
    def set_currency_options(self, labels: Sequence[str]) -> None: ...
    def set_selection(self, from_label: str, to_label: str) -> None: ...
    def show_status(self, message: str, date_line: str, source_line: str) -> None: ...
    def show_result(self, result: ResultView, fallback: str) -> None: ...
    def clear_result(self) -> None: ...
    def show_amount_error(self, message: str) -> None: ...
    def show_date_error(self, message: str) -> None: ...
    def show_currency_error(self, message: str) -> None: ...
    def set_load_enabled(self, enabled: bool) -> None: ...
    def refresh_convert_button(self) -> None: ...
    def ask_use_cache(self, cached_date: str) -> bool: ...
    def schedule_poll(self) -> None: ...


class ConverterController:
    def __init__(
        self,
        service: RatesUseCases,
        view: ConverterView,
        loader: Optional[LatestOnlyLoader] = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._service = service
        self._view = view
        self._loader = loader if loader is not None else LatestOnlyLoader(service.load_rates)
        self._today = today

        self._is_loading = False
        self._loading_date: Optional[date] = None
        self._convert_after_load = False
        self._has_result = False
        self._active_outcome: Optional[RateLoadOutcome] = None
        self._active_requested_date: Optional[date] = None
        self.last_submitted_date_text = _fmt(today())

        self._label_to_code: dict[str, str] = {}
        self._code_to_label: dict[str, str] = {}

    # ------------------------------------------------------------------ queries

    @property
    def is_loading(self) -> bool:
        return self._is_loading

    @property
    def active_outcome(self) -> Optional[RateLoadOutcome]:
        return self._active_outcome

    def convert_enabled(self, inputs: FormInputs) -> bool:
        return can_convert(inputs.amount, inputs.from_label, inputs.to_label, self._is_loading)

    # ------------------------------------------------------------------ events

    def start(self) -> None:
        """Load today's rates when the window opens."""
        self._start_rate_load(self._today())

    def on_amount_changed(self) -> None:
        self._view.show_amount_error("")
        self._clear_result()
        self._view.refresh_convert_button()

    def on_date_changed(self) -> None:
        self._view.show_date_error("")
        self._clear_result()

    def on_currency_selected(self) -> None:
        self._view.show_currency_error("")
        self._clear_result()
        self._view.refresh_convert_button()

    def on_date_focus_out(self) -> None:
        text = self._view.read_inputs().date.strip()
        if text == self.last_submitted_date_text:
            return
        try:
            parsed = parse_rate_date(text)
        except ValidationError as exc:
            self._view.show_date_error(str(exc))
            self._clear_result()
            return
        self._view.show_date_error("")
        self._start_rate_load(parsed)

    def on_load_date(self) -> None:
        self._view.show_date_error("")
        self._clear_result()
        try:
            parsed = parse_rate_date(self._view.read_inputs().date)
        except ValidationError as exc:
            self._view.show_date_error(str(exc))
            return
        self._start_rate_load(parsed)

    def on_swap(self) -> None:
        inputs = self._view.read_inputs()
        was_converted = self._has_result
        self._view.set_selection(inputs.to_label, inputs.from_label)
        self._view.show_currency_error("")
        self._clear_result()
        self._view.refresh_convert_button()
        if was_converted and inputs.from_label and inputs.to_label and inputs.amount.strip():
            self.on_convert()

    def on_convert(self) -> None:
        inputs = self._view.read_inputs()
        self._view.show_amount_error("")
        self._view.show_date_error("")
        self._view.show_currency_error("")
        self._clear_result()

        try:
            parsed_date = parse_rate_date(inputs.date)
        except ValidationError as exc:
            self._view.show_date_error(str(exc))
            return

        if self._is_loading:
            if self._loading_date == parsed_date:
                self._convert_after_load = True
            else:
                self._start_rate_load(parsed_date, convert_after=True)
            return

        if parsed_date != self._active_requested_date:
            self._start_rate_load(parsed_date, convert_after=True)
            return

        outcome = self._active_outcome
        if outcome is None or not outcome.is_usable or outcome.snapshot is None:
            return

        try:
            amount = parse_amount(inputs.amount)
        except ValidationError as exc:
            self._view.show_amount_error(str(exc))
            return

        available = {MDL_CODE, *outcome.snapshot.rates.keys()}
        try:
            from_code, to_code = validate_currency_selection(
                self._code_of(inputs.from_label), self._code_of(inputs.to_label), available
            )
        except ValidationError as exc:
            self._view.show_currency_error(str(exc))
            return

        request = ConversionRequest(
            amount=amount, from_code=from_code, to_code=to_code, requested_date=parsed_date
        )
        try:
            result = self._service.convert(request, outcome)
        except (ConversionError, ValidationError) as exc:
            self._view.show_currency_error(str(exc))
            return

        self._has_result = True
        self._view.show_result(format_result(amount, result), fallback_message(outcome))

    def poll(self) -> bool:
        """Process finished background loads. Returns True while polling must continue."""
        for generation, requested_date, outcome in self._loader.drain():
            self._handle_load_outcome(generation, requested_date, outcome)
        return self._is_loading or self._loader.has_pending()

    # ------------------------------------------------------------------ internals

    def _code_of(self, label: str) -> str:
        label = label.strip()
        return self._label_to_code.get(label, "") if label else ""

    def _clear_result(self) -> None:
        self._has_result = False
        self._view.clear_result()

    def _clear_currency_selectors(self) -> None:
        self._label_to_code.clear()
        self._code_to_label.clear()
        self._view.set_currency_options(())
        self._view.set_selection("", "")

    def _populate_currencies(self, snapshot: RatesSnapshot) -> None:
        inputs = self._view.read_inputs()
        prev_from = self._code_of(inputs.from_label)
        prev_to = self._code_of(inputs.to_label)

        options = list_currency_options(snapshot)
        self._label_to_code = {label: code for code, label in options}
        self._code_to_label = {code: label for code, label in options}
        self._view.set_currency_options(tuple(label for _, label in options))

        selection = restore_selection(prev_from, prev_to, self._code_to_label, snapshot.date)
        self._view.set_selection(selection.from_label, selection.to_label)
        self._view.show_currency_error(selection.error)

    def _start_rate_load(self, target_date: date, convert_after: bool = False) -> None:
        self._is_loading = True
        self._loading_date = target_date
        self._convert_after_load = convert_after
        self.last_submitted_date_text = _fmt(target_date)

        self._view.show_date_error("")
        self._clear_result()
        self._view.show_status(f"Загрузка курсов на {_fmt(target_date)}...", NO_DATE, NO_SOURCE)
        self._view.set_load_enabled(False)
        self._view.refresh_convert_button()

        self._loader.start(target_date)
        self._view.schedule_poll()

    def _handle_load_outcome(self, generation: int, requested_date: date, outcome: RateLoadOutcome) -> None:
        if not self._loader.is_current(generation):
            return

        self._is_loading = False
        self._loading_date = None
        should_convert = self._convert_after_load
        self._convert_after_load = False
        self._view.set_load_enabled(True)

        if outcome.status == RateLoadStatus.CACHE_OFFER and outcome.snapshot is not None:
            self._active_outcome = None
            self._active_requested_date = None
            self._clear_currency_selectors()
            self._clear_result()
            self._view.show_status(
                "Не удалось подключиться к bnm.md. Ожидается выбор локального кэша.",
                NO_DATE,
                NO_SOURCE,
            )
            self._view.refresh_convert_button()

            accepted = self._view.ask_use_cache(_fmt(outcome.snapshot.date))
            if not self._loader.is_current(generation):
                return
            outcome = (
                self._service.accept_cache_offer(outcome)
                if accepted
                else self._service.decline_cache_offer(outcome)
            )

        if outcome.is_usable and outcome.snapshot is not None and outcome.source is not None:
            self._active_outcome = outcome
            self._active_requested_date = requested_date
            self._populate_currencies(outcome.snapshot)
            message = (
                "Курсы успешно загружены."
                if outcome.status == RateLoadStatus.FRESH
                else outcome.message or "Загружен резервный набор курсов."
            )
            self._view.show_status(
                message,
                f"Дата курса: {_fmt(outcome.snapshot.date)}",
                f"Источник: {outcome.source.value}",
            )
        else:
            self._active_outcome = None
            self._active_requested_date = None
            self._clear_currency_selectors()
            self._clear_result()
            self._view.show_status(outcome.message or "Курсы валют недоступны.", NO_DATE, NO_SOURCE)

        self._view.refresh_convert_button()
        if should_convert and self._active_outcome is not None and self._active_outcome.is_usable:
            self.on_convert()
