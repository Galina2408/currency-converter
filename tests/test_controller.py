"""ConverterController tested without Tkinter, through a fake view (SOLID: S and D)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Callable, Optional, Sequence

from converter.background import LatestOnlyLoader
from converter.controller import ConverterController, FormInputs
from converter.models import CurrencyRate, NetworkError, RatesSnapshot
from converter.presentation import ResultView
from converter.rates_service import RatesService

TODAY = date(2026, 12, 9)
USD_LABEL = "USD — US Dollar"
MDL_LABEL = "MDL — Молдавский лей"


def snapshot(day: date = TODAY) -> RatesSnapshot:
    return RatesSnapshot(
        date=day,
        rates={
            "USD": CurrencyRate(code="USD", name="US Dollar", rate_per_unit=Decimal("18.5843")),
            "EUR": CurrencyRate(code="EUR", name="Euro", rate_per_unit=Decimal("20")),
        },
    )


class Source:
    def __init__(self, offline: bool = False) -> None:
        self.offline = offline

    def fetch_xml(self, target_date: date) -> bytes:
        if self.offline:
            raise NetworkError("offline")
        return target_date.isoformat().encode()


class Store:
    def __init__(self, cached: Optional[RatesSnapshot] = None) -> None:
        self.cached = cached

    def save(self, snap: RatesSnapshot) -> None:
        self.cached = snap

    def inspect(self) -> tuple[Optional[RatesSnapshot], bool]:
        return self.cached, False


class FakeView:
    """Implements ConverterView in memory: records what the controller shows."""

    def __init__(self, cache_answer: bool = True) -> None:
        self.amount = ""
        self.date = TODAY.strftime("%d.%m.%Y")
        self.from_label = ""
        self.to_label = ""
        self.options: tuple[str, ...] = ()
        self.status = ("", "", "")
        self.result: Optional[ResultView] = None
        self.fallback = ""
        self.amount_error = ""
        self.date_error = ""
        self.currency_error = ""
        self.load_enabled = True
        self.convert_enabled = False
        self.cache_answer = cache_answer
        self.asked_cache: list[str] = []
        self.controller: Optional[ConverterController] = None

    def read_inputs(self) -> FormInputs:
        return FormInputs(self.amount, self.date, self.from_label, self.to_label)

    def set_currency_options(self, labels: Sequence[str]) -> None:
        self.options = tuple(labels)

    def set_selection(self, from_label: str, to_label: str) -> None:
        self.from_label, self.to_label = from_label, to_label

    def show_status(self, message: str, date_line: str, source_line: str) -> None:
        self.status = (message, date_line, source_line)

    def show_result(self, result: ResultView, fallback: str) -> None:
        self.result, self.fallback = result, fallback

    def clear_result(self) -> None:
        self.result, self.fallback = None, ""

    def show_amount_error(self, message: str) -> None:
        self.amount_error = message

    def show_date_error(self, message: str) -> None:
        self.date_error = message

    def show_currency_error(self, message: str) -> None:
        self.currency_error = message

    def set_load_enabled(self, enabled: bool) -> None:
        self.load_enabled = enabled

    def refresh_convert_button(self) -> None:
        assert self.controller is not None
        self.convert_enabled = self.controller.convert_enabled(self.read_inputs())

    def ask_use_cache(self, cached_date: str) -> bool:
        self.asked_cache.append(cached_date)
        return self.cache_answer

    def schedule_poll(self) -> None:
        pass


class Jobs:
    def __init__(self) -> None:
        self.jobs: list[Callable[[], None]] = []

    def __call__(self, job: Callable[[], None]) -> None:
        self.jobs.append(job)

    def run(self) -> None:
        jobs, self.jobs = self.jobs, []
        for job in jobs:
            job()


def make(offline: bool = False, cached: Optional[RatesSnapshot] = None, cache_answer: bool = True):
    service = RatesService(
        client=Source(offline), cache=Store(cached), parser=lambda _payload: snapshot()
    )
    view = FakeView(cache_answer)
    jobs = Jobs()
    controller = ConverterController(
        service, view, loader=LatestOnlyLoader(service.load_rates, spawn=jobs), today=lambda: TODAY
    )
    view.controller = controller
    return controller, view, jobs


def finish_loading(controller: ConverterController, jobs: Jobs) -> None:
    jobs.run()
    controller.poll()


def loaded():
    controller, view, jobs = make()
    controller.start()
    finish_loading(controller, jobs)
    return controller, view, jobs


def test_start_loads_rates_and_fills_currency_list() -> None:
    controller, view, jobs = make()
    controller.start()
    assert view.load_enabled is False  # button disabled while loading
    assert controller.is_loading

    finish_loading(controller, jobs)

    assert view.status == ("Курсы успешно загружены.", "Дата курса: 09.12.2026", f"Источник: {controller.active_outcome.source.value}")
    assert view.load_enabled is True
    assert MDL_LABEL in view.options and USD_LABEL in view.options


def test_convert_button_disabled_until_all_fields_filled() -> None:
    controller, view, _ = loaded()
    view.refresh_convert_button()
    assert view.convert_enabled is False

    view.amount, view.from_label, view.to_label = "100", USD_LABEL, MDL_LABEL
    view.refresh_convert_button()
    assert view.convert_enabled is True


def test_convert_shows_result() -> None:
    controller, view, _ = loaded()
    view.amount, view.from_label, view.to_label = "100", USD_LABEL, MDL_LABEL

    controller.on_convert()

    assert view.result is not None
    assert view.result.amount_line == "100.00 USD = 1858.43 MDL"
    assert view.fallback == ""


def test_invalid_amount_shows_error_and_no_result() -> None:
    controller, view, _ = loaded()
    view.amount, view.from_label, view.to_label = "abc", USD_LABEL, MDL_LABEL

    controller.on_convert()

    assert view.amount_error != ""
    assert view.result is None


def test_swap_after_result_reconverts_in_reverse_direction() -> None:
    controller, view, _ = loaded()
    view.amount, view.from_label, view.to_label = "100", USD_LABEL, MDL_LABEL
    controller.on_convert()

    controller.on_swap()

    assert (view.from_label, view.to_label) == (MDL_LABEL, USD_LABEL)
    assert view.result is not None and view.result.amount_line == "100.00 MDL = 5.38 USD"


def test_typing_new_amount_clears_old_result() -> None:
    controller, view, _ = loaded()
    view.amount, view.from_label, view.to_label = "100", USD_LABEL, MDL_LABEL
    controller.on_convert()

    view.amount = "200"
    controller.on_amount_changed()

    assert view.result is None


def test_offline_user_accepts_cache() -> None:
    controller, view, jobs = make(offline=True, cached=snapshot(date(2026, 12, 8)), cache_answer=True)
    controller.start()
    finish_loading(controller, jobs)

    assert view.asked_cache == ["08.12.2026"]
    assert view.status[1] == "Дата курса: 08.12.2026"
    assert "кэш" in view.status[0]
    assert USD_LABEL in view.options


def test_offline_user_declines_cache() -> None:
    controller, view, jobs = make(offline=True, cached=snapshot(), cache_answer=False)
    controller.start()
    finish_loading(controller, jobs)

    assert controller.active_outcome is None
    assert view.options == ()
    assert view.status[1] == "Дата курса: —"


def test_offline_without_cache_shows_message_without_crash() -> None:
    controller, view, jobs = make(offline=True)
    controller.start()
    finish_loading(controller, jobs)

    assert view.asked_cache == []
    assert "bnm.md" in view.status[0]
    assert view.options == ()


def test_convert_for_other_date_loads_rates_first_then_converts() -> None:
    controller, view, jobs = loaded()
    view.amount, view.from_label, view.to_label = "100", USD_LABEL, MDL_LABEL
    view.date = "08.12.2026"

    controller.on_convert()
    assert controller.is_loading and view.result is None

    finish_loading(controller, jobs)
    assert view.result is not None


def test_invalid_date_on_focus_out_shows_error() -> None:
    controller, view, _ = loaded()
    view.date = "31.02.2026"

    controller.on_date_focus_out()

    assert view.date_error != ""
    assert controller.is_loading is False


def test_older_load_result_is_ignored_when_newer_request_started() -> None:
    controller, view, jobs = make()
    controller.start()  # request #1 (today)
    view.date = "08.12.2026"
    controller.on_load_date()  # request #2 supersedes #1

    finish_loading(controller, jobs)

    assert controller.last_submitted_date_text == "08.12.2026"
    assert controller.is_loading is False
