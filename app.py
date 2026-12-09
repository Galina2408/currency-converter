"""Tkinter/ttk desktop GUI entry point for the BNM Currency Converter."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from converter.background import LatestOnlyLoader
from converter.bnm_client import BnmClient
from converter.cache import RatesCache
from converter.conversion import list_currency_options
from converter.models import (
    ConversionError,
    ConversionRequest,
    ConversionResult,
    MDL_CODE,
    RateLoadOutcome,
    RateLoadStatus,
    RatesSnapshot,
    ValidationError,
)
from converter.presentation import can_convert, fallback_message, format_result, restore_selection
from converter.rates_service import RatesService
from converter.validation import parse_amount, parse_rate_date, validate_currency_selection


class CurrencyConverterApp:
    """Russian-language Tkinter/ttk UI delegating all business logic to ``converter``."""

    def __init__(
        self,
        root: tk.Tk,
        service: RatesService,
    ) -> None:
        self.root = root
        # Dependency Inversion: the service is created in main() and injected here.
        self._service = service
        # Single Responsibility: threading / stale-result filtering live in LatestOnlyLoader.
        self._loader = LatestOnlyLoader(self._service.load_rates)

        self.root.title("Конвертер валют НБМ")
        self.root.minsize(580, 500)
        self.root.resizable(True, True)

        self._is_loading = False
        self._loading_date: Optional[date] = None
        self._convert_after_load = False
        self._has_result = False
        self._polling_active = False

        self._active_outcome: Optional[RateLoadOutcome] = None
        self._active_requested_date: Optional[date] = None
        self._last_submitted_date_str = date.today().strftime("%d.%m.%Y")

        self._label_to_code: dict[str, str] = {}
        self._code_to_label: dict[str, str] = {}

        self.amount_var = tk.StringVar()
        self.date_var = tk.StringVar(value=self._last_submitted_date_str)
        self.from_var = tk.StringVar()
        self.to_var = tk.StringVar()

        self.amount_error_var = tk.StringVar()
        self.date_error_var = tk.StringVar()
        self.currency_error_var = tk.StringVar()

        self.status_message_var = tk.StringVar(value="Загрузка курсов...")
        self.status_date_var = tk.StringVar(value="Дата курса: —")
        self.status_source_var = tk.StringVar(value="Источник: —")

        self.result_amount_var = tk.StringVar(value="—")
        self.result_rate_var = tk.StringVar(value="—")
        self.result_date_var = tk.StringVar(value="Дата курса: —")
        self.result_source_var = tk.StringVar(value="Источник: —")
        self.result_note_var = tk.StringVar()
        self.result_fallback_var = tk.StringVar()

        self._build_ui()
        self._bind_events()
        self._update_convert_button_state()

        self.root.after(0, lambda: self._start_rate_load(date.today()))

    def _build_ui(self) -> None:
        style = ttk.Style(self.root)
        style.configure("Error.TLabel", foreground="#b00020")
        style.configure("Note.TLabel", foreground="#1b5e20")
        style.configure("Warning.TLabel", foreground="#8a5300")
        style.configure("ResultValue.TLabel", font=("TkDefaultFont", 12, "bold"))

        container = ttk.Frame(self.root, padding=16)
        container.pack(fill=tk.BOTH, expand=True)
        container.columnconfigure(1, weight=1)

        # Row 0-1: Amount
        ttk.Label(container, text="Сумма:").grid(row=0, column=0, sticky=tk.W, pady=(0, 2))
        self.amount_entry = ttk.Entry(container, textvariable=self.amount_var)
        self.amount_entry.grid(row=0, column=1, columnspan=2, sticky=tk.EW, padx=(8, 0), pady=(0, 2))

        self.amount_error_label = ttk.Label(
            container,
            textvariable=self.amount_error_var,
            style="Error.TLabel",
            wraplength=420,
        )
        self.amount_error_label.grid(row=1, column=1, columnspan=2, sticky=tk.W, padx=(8, 0), pady=(0, 8))

        # Row 2-3: Rate date
        ttk.Label(container, text="Дата курса (ДД.ММ.ГГГГ):").grid(
            row=2, column=0, sticky=tk.W, pady=(0, 2)
        )
        self.date_entry = ttk.Entry(container, textvariable=self.date_var)
        self.date_entry.grid(row=2, column=1, sticky=tk.EW, padx=(8, 8), pady=(0, 2))

        self.load_date_button = ttk.Button(
            container,
            text="Загрузить",
            command=self.on_load_date,
        )
        self.load_date_button.grid(row=2, column=2, sticky=tk.E, pady=(0, 2))

        self.date_error_label = ttk.Label(
            container,
            textvariable=self.date_error_var,
            style="Error.TLabel",
            wraplength=420,
        )
        self.date_error_label.grid(row=3, column=1, columnspan=2, sticky=tk.W, padx=(8, 0), pady=(0, 8))

        # Row 4: From currency
        ttk.Label(container, text="Из:").grid(row=4, column=0, sticky=tk.W, pady=(0, 8))
        self.from_combo = ttk.Combobox(
            container,
            textvariable=self.from_var,
            state="readonly",
        )
        self.from_combo.grid(row=4, column=1, columnspan=2, sticky=tk.EW, padx=(8, 0), pady=(0, 8))

        # Row 5: Swap button
        self.swap_button = ttk.Button(
            container,
            text="Поменять валюты",
            command=self.on_swap,
        )
        self.swap_button.grid(row=5, column=1, columnspan=2, sticky=tk.W, padx=(8, 0), pady=(0, 8))

        # Row 6-7: To currency
        ttk.Label(container, text="В:").grid(row=6, column=0, sticky=tk.W, pady=(0, 2))
        self.to_combo = ttk.Combobox(
            container,
            textvariable=self.to_var,
            state="readonly",
        )
        self.to_combo.grid(row=6, column=1, columnspan=2, sticky=tk.EW, padx=(8, 0), pady=(0, 2))

        self.currency_error_label = ttk.Label(
            container,
            textvariable=self.currency_error_var,
            style="Error.TLabel",
            wraplength=420,
        )
        self.currency_error_label.grid(row=7, column=1, columnspan=2, sticky=tk.W, padx=(8, 0), pady=(0, 10))

        # Row 8: Convert button
        self.convert_button = ttk.Button(
            container,
            text="Конвертировать",
            command=self.on_convert,
            state=tk.DISABLED,
        )
        self.convert_button.grid(row=8, column=0, columnspan=3, sticky=tk.EW, pady=(0, 14))

        # Row 9: Persistent status area
        status_frame = ttk.LabelFrame(container, text="Статус курсов", padding=10)
        status_frame.grid(row=9, column=0, columnspan=3, sticky=tk.EW, pady=(0, 12))
        status_frame.columnconfigure(0, weight=1)

        ttk.Label(
            status_frame,
            textvariable=self.status_message_var,
            wraplength=520,
        ).grid(row=0, column=0, sticky=tk.W, pady=(0, 4))
        ttk.Label(status_frame, textvariable=self.status_date_var).grid(
            row=1, column=0, sticky=tk.W, pady=(0, 2)
        )
        ttk.Label(status_frame, textvariable=self.status_source_var).grid(
            row=2, column=0, sticky=tk.W
        )

        # Row 10: Conversion result area
        result_frame = ttk.LabelFrame(container, text="Результат конвертации", padding=10)
        result_frame.grid(row=10, column=0, columnspan=3, sticky=tk.NSEW)
        result_frame.columnconfigure(0, weight=1)
        container.rowconfigure(10, weight=1)

        ttk.Label(
            result_frame,
            textvariable=self.result_amount_var,
            style="ResultValue.TLabel",
        ).grid(row=0, column=0, sticky=tk.W, pady=(0, 4))
        ttk.Label(result_frame, textvariable=self.result_rate_var).grid(
            row=1, column=0, sticky=tk.W, pady=(0, 4)
        )
        ttk.Label(result_frame, textvariable=self.result_date_var).grid(
            row=2, column=0, sticky=tk.W, pady=(0, 2)
        )
        ttk.Label(result_frame, textvariable=self.result_source_var).grid(
            row=3, column=0, sticky=tk.W, pady=(0, 4)
        )
        ttk.Label(
            result_frame,
            textvariable=self.result_note_var,
            style="Note.TLabel",
            wraplength=520,
        ).grid(row=4, column=0, sticky=tk.W, pady=(0, 2))
        ttk.Label(
            result_frame,
            textvariable=self.result_fallback_var,
            style="Warning.TLabel",
            wraplength=520,
        ).grid(row=5, column=0, sticky=tk.W)

    def _bind_events(self) -> None:
        self.amount_var.trace_add("write", self._on_amount_changed)
        self.date_var.trace_add("write", self._on_date_changed)
        self.from_var.trace_add("write", self._on_currency_var_changed)
        self.to_var.trace_add("write", self._on_currency_var_changed)

        self.amount_entry.bind("<Return>", lambda _event: self.on_convert())
        self.date_entry.bind("<Return>", lambda _event: self.on_load_date())
        self.date_entry.bind("<FocusOut>", self._on_date_focus_out)
        self.from_combo.bind("<<ComboboxSelected>>", self._on_currency_selected)
        self.to_combo.bind("<<ComboboxSelected>>", self._on_currency_selected)

    def _on_amount_changed(self, *_args: object) -> None:
        self.amount_error_var.set("")
        self._clear_result()
        self._update_convert_button_state()

    def _on_date_changed(self, *_args: object) -> None:
        self.date_error_var.set("")
        self._clear_result()

    def _on_currency_var_changed(self, *_args: object) -> None:
        self._update_convert_button_state()

    def _on_currency_selected(self, _event: object) -> None:
        self.currency_error_var.set("")
        self._clear_result()
        self._update_convert_button_state()

    def _on_date_focus_out(self, _event: object) -> None:
        current_text = self.date_var.get().strip()
        if current_text == self._last_submitted_date_str:
            return
        try:
            parsed_date = parse_rate_date(current_text)
        except ValidationError as exc:
            self.date_error_var.set(str(exc))
            self._clear_result()
            return
        self.date_error_var.set("")
        self._start_rate_load(parsed_date)

    def _update_convert_button_state(self) -> None:
        if can_convert(
            self.amount_var.get(), self.from_var.get(), self.to_var.get(), self._is_loading
        ):
            self.convert_button.configure(state=tk.NORMAL)
        else:
            self.convert_button.configure(state=tk.DISABLED)

    def _clear_result(self) -> None:
        self._has_result = False
        self.result_amount_var.set("—")
        self.result_rate_var.set("—")
        self.result_date_var.set("Дата курса: —")
        self.result_source_var.set("Источник: —")
        self.result_note_var.set("")
        self.result_fallback_var.set("")

    def _clear_currency_selectors(self) -> None:
        self._label_to_code.clear()
        self._code_to_label.clear()
        self.from_combo.configure(values=())
        self.to_combo.configure(values=())
        self.from_var.set("")
        self.to_var.set("")

    def _populate_currencies(self, snapshot: RatesSnapshot) -> None:
        prev_from_code = self._get_selected_code(self.from_var)
        prev_to_code = self._get_selected_code(self.to_var)

        options = list_currency_options(snapshot)
        self._label_to_code = {label: code for code, label in options}
        self._code_to_label = {code: label for code, label in options}
        labels = tuple(label for _, label in options)

        self.from_combo.configure(values=labels)
        self.to_combo.configure(values=labels)

        selection = restore_selection(
            prev_from_code, prev_to_code, self._code_to_label, snapshot.date
        )
        self.from_var.set(selection.from_label)
        self.to_var.set(selection.to_label)
        self.currency_error_var.set(selection.error)

    def _get_selected_code(self, var: tk.StringVar) -> str:
        label = var.get().strip()
        if not label:
            return ""
        return self._label_to_code.get(label, "")

    def on_load_date(self) -> None:
        """Validate the rate-date field and initiate background rate loading."""
        self.date_error_var.set("")
        self._clear_result()
        try:
            parsed_date = parse_rate_date(self.date_var.get())
        except ValidationError as exc:
            self.date_error_var.set(str(exc))
            return

        self._start_rate_load(parsed_date)

    def _start_rate_load(self, target_date: date, convert_after: bool = False) -> None:
        self._is_loading = True
        self._loading_date = target_date
        self._convert_after_load = convert_after
        self._last_submitted_date_str = target_date.strftime("%d.%m.%Y")

        self.date_error_var.set("")
        self._clear_result()
        self.status_message_var.set(
            f"Загрузка курсов на {target_date.strftime('%d.%m.%Y')}..."
        )
        self.status_date_var.set("Дата курса: —")
        self.status_source_var.set("Источник: —")
        self.load_date_button.configure(state=tk.DISABLED)
        self._update_convert_button_state()

        self._loader.start(target_date)
        self._ensure_queue_polling()

    def _ensure_queue_polling(self) -> None:
        if not self._polling_active:
            self._polling_active = True
            self.root.after(25, self._poll_result_queue)

    def _poll_result_queue(self) -> None:
        for generation, requested_date, outcome in self._loader.drain():
            self._handle_load_outcome(generation, requested_date, outcome)

        if self._is_loading or self._loader.has_pending():
            try:
                self.root.after(25, self._poll_result_queue)
            except tk.TclError:
                self._polling_active = False
        else:
            self._polling_active = False

    def _handle_load_outcome(
        self,
        generation: int,
        requested_date: date,
        outcome: RateLoadOutcome,
    ) -> None:
        if not self._loader.is_current(generation):
            return

        self._is_loading = False
        self._loading_date = None
        should_convert = self._convert_after_load
        self._convert_after_load = False
        self.load_date_button.configure(state=tk.NORMAL)

        if outcome.status == RateLoadStatus.CACHE_OFFER and outcome.snapshot is not None:
            self._active_outcome = None
            self._active_requested_date = None
            self._clear_currency_selectors()
            self._clear_result()
            self.status_date_var.set("Дата курса: —")
            self.status_source_var.set("Источник: —")
            self.status_message_var.set(
                "Не удалось подключиться к bnm.md. Ожидается выбор локального кэша."
            )
            self._update_convert_button_state()

            cached_date_str = outcome.snapshot.date.strftime("%d.%m.%Y")
            accepted = messagebox.askyesno(
                title="Ошибка сети",
                message=(
                    "Не удалось загрузить курсы с официального сайта bnm.md.\n\n"
                    f"Найден сохраненный локальный кэш за {cached_date_str}.\n"
                    "Использовать сохраненные курсы?"
                ),
                parent=self.root,
            )
            if not self._loader.is_current(generation):
                return

            if accepted:
                outcome = self._service.accept_cache_offer(outcome)
            else:
                outcome = self._service.decline_cache_offer(outcome)

        if outcome.is_usable and outcome.snapshot is not None and outcome.source is not None:
            self._active_outcome = outcome
            self._active_requested_date = requested_date
            self._populate_currencies(outcome.snapshot)
            self.status_date_var.set(
                f"Дата курса: {outcome.snapshot.date.strftime('%d.%m.%Y')}"
            )
            self.status_source_var.set(f"Источник: {outcome.source.value}")
            if outcome.status == RateLoadStatus.FRESH:
                self.status_message_var.set("Курсы успешно загружены.")
            else:
                self.status_message_var.set(
                    outcome.message or "Загружен резервный набор курсов."
                )
        else:
            self._active_outcome = None
            self._active_requested_date = None
            self._clear_currency_selectors()
            self._clear_result()
            self.status_date_var.set("Дата курса: —")
            self.status_source_var.set("Источник: —")
            self.status_message_var.set(outcome.message or "Курсы валют недоступны.")

        self._update_convert_button_state()
        if should_convert and self._active_outcome is not None and self._active_outcome.is_usable:
            self.on_convert()

    def on_swap(self) -> None:
        """Exchange source and target currency selections."""
        from_val = self.from_var.get()
        to_val = self.to_var.get()
        was_converted = self._has_result

        self.from_var.set(to_val)
        self.to_var.set(from_val)
        self.currency_error_var.set("")
        self._clear_result()
        self._update_convert_button_state()

        if was_converted and from_val and to_val and self.amount_var.get().strip():
            self.on_convert()

    def on_convert(self) -> None:
        """Validate all inputs and display conversion result via the core service."""
        self.amount_error_var.set("")
        self.date_error_var.set("")
        self.currency_error_var.set("")
        self._clear_result()

        try:
            parsed_date = parse_rate_date(self.date_var.get())
        except ValidationError as exc:
            self.date_error_var.set(str(exc))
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

        if (
            self._active_outcome is None
            or not self._active_outcome.is_usable
            or self._active_outcome.snapshot is None
        ):
            self.status_message_var.set(
                self.status_message_var.get() or "Нет доступного набора курсов для конвертации."
            )
            return

        try:
            amount = parse_amount(self.amount_var.get())
        except ValidationError as exc:
            self.amount_error_var.set(str(exc))
            return

        available_codes = {MDL_CODE, *self._active_outcome.snapshot.rates.keys()}
        from_code = self._get_selected_code(self.from_var)
        to_code = self._get_selected_code(self.to_var)
        try:
            from_code, to_code = validate_currency_selection(
                from_code,
                to_code,
                available_codes,
            )
        except ValidationError as exc:
            self.currency_error_var.set(str(exc))
            return

        request = ConversionRequest(
            amount=amount,
            from_code=from_code,
            to_code=to_code,
            requested_date=parsed_date,
        )
        try:
            result = self._service.convert(request, self._active_outcome)
        except (ConversionError, ValidationError) as exc:
            self.currency_error_var.set(str(exc))
            return

        self._display_result(amount, result)

    def _display_result(self, entered_amount: Decimal, result: ConversionResult) -> None:
        self._has_result = True
        view = format_result(entered_amount, result)
        self.result_amount_var.set(view.amount_line)
        self.result_rate_var.set(view.rate_line)
        self.result_date_var.set(view.date_line)
        self.result_source_var.set(view.source_line)
        self.result_note_var.set(view.note)
        self.result_fallback_var.set(fallback_message(self._active_outcome))


def build_service() -> RatesService:
    """Composition root: the only place that knows the concrete implementations."""
    return RatesService(client=BnmClient(), cache=RatesCache())


def main() -> None:
    """Launch the BNM Currency Converter desktop application."""
    root = tk.Tk()
    CurrencyConverterApp(root, build_service())
    root.mainloop()


if __name__ == "__main__":
    main()
