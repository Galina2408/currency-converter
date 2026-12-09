"""Tkinter/ttk desktop GUI entry point for the BNM Currency Converter.

SOLID / Single Responsibility: this module only builds widgets and forwards events.
Screen state and decisions live in ``converter.controller.ConverterController``,
business logic in ``converter.rates_service``. Concrete classes are wired in
``build_service()`` (composition root).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Sequence

from converter.bnm_client import BnmClient
from converter.cache import RatesCache
from converter.controller import ConverterController, FormInputs
from converter.ports import RatesUseCases
from converter.presentation import ResultView
from converter.rates_service import RatesService


class CurrencyConverterApp:
    """Tkinter implementation of ``ConverterView``: draws the window, nothing else."""

    def __init__(self, root: tk.Tk, service: RatesUseCases) -> None:
        self.root = root
        self.root.title("Конвертер валют НБМ")
        self.root.minsize(580, 500)
        self.root.resizable(True, True)

        self._polling_active = False
        self.controller = ConverterController(service, self)

        self.amount_var = tk.StringVar()
        self.date_var = tk.StringVar(value=self.controller.last_submitted_date_text)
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
        self.refresh_convert_button()

        self.root.after(0, self.controller.start)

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
            command=self.controller.on_load_date,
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
            command=self.controller.on_swap,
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
            command=self.controller.on_convert,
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
        c = self.controller
        self.amount_var.trace_add("write", lambda *_: c.on_amount_changed())
        self.date_var.trace_add("write", lambda *_: c.on_date_changed())
        self.from_var.trace_add("write", lambda *_: self.refresh_convert_button())
        self.to_var.trace_add("write", lambda *_: self.refresh_convert_button())

        self.amount_entry.bind("<Return>", lambda _e: c.on_convert())
        self.date_entry.bind("<Return>", lambda _e: c.on_load_date())
        self.date_entry.bind("<FocusOut>", lambda _e: c.on_date_focus_out())
        self.from_combo.bind("<<ComboboxSelected>>", lambda _e: c.on_currency_selected())
        self.to_combo.bind("<<ComboboxSelected>>", lambda _e: c.on_currency_selected())

    # ------------------------------------------------------------ ConverterView

    def read_inputs(self) -> FormInputs:
        return FormInputs(
            amount=self.amount_var.get(),
            date=self.date_var.get(),
            from_label=self.from_var.get(),
            to_label=self.to_var.get(),
        )

    def set_currency_options(self, labels: Sequence[str]) -> None:
        self.from_combo.configure(values=tuple(labels))
        self.to_combo.configure(values=tuple(labels))

    def set_selection(self, from_label: str, to_label: str) -> None:
        self.from_var.set(from_label)
        self.to_var.set(to_label)

    def show_status(self, message: str, date_line: str, source_line: str) -> None:
        self.status_message_var.set(message)
        self.status_date_var.set(date_line)
        self.status_source_var.set(source_line)

    def show_result(self, result: ResultView, fallback: str) -> None:
        self.result_amount_var.set(result.amount_line)
        self.result_rate_var.set(result.rate_line)
        self.result_date_var.set(result.date_line)
        self.result_source_var.set(result.source_line)
        self.result_note_var.set(result.note)
        self.result_fallback_var.set(fallback)

    def clear_result(self) -> None:
        self.result_amount_var.set("—")
        self.result_rate_var.set("—")
        self.result_date_var.set("Дата курса: —")
        self.result_source_var.set("Источник: —")
        self.result_note_var.set("")
        self.result_fallback_var.set("")

    def show_amount_error(self, message: str) -> None:
        self.amount_error_var.set(message)

    def show_date_error(self, message: str) -> None:
        self.date_error_var.set(message)

    def show_currency_error(self, message: str) -> None:
        self.currency_error_var.set(message)

    def set_load_enabled(self, enabled: bool) -> None:
        self.load_date_button.configure(state=tk.NORMAL if enabled else tk.DISABLED)

    def refresh_convert_button(self) -> None:
        enabled = self.controller.convert_enabled(self.read_inputs())
        self.convert_button.configure(state=tk.NORMAL if enabled else tk.DISABLED)

    def ask_use_cache(self, cached_date: str) -> bool:
        return messagebox.askyesno(
            title="Ошибка сети",
            message=(
                "Не удалось загрузить курсы с официального сайта bnm.md.\n\n"
                f"Найден сохраненный локальный кэш за {cached_date}.\n"
                "Использовать сохраненные курсы?"
            ),
            parent=self.root,
        )

    def schedule_poll(self) -> None:
        if not self._polling_active:
            self._polling_active = True
            self.root.after(25, self._poll)

    def _poll(self) -> None:
        if self.controller.poll():
            try:
                self.root.after(25, self._poll)
            except tk.TclError:
                self._polling_active = False
        else:
            self._polling_active = False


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
