# Quickstart: BNM Currency Converter

## Prerequisites

- Python 3.10 or later with Tkinter/ttk available.
- pytest installed for development and test runs.
- Network access to the BNM official rate source for live conversions. The test suite
  does not need network access.

## Setup

Install the only development dependency:

```text
python -m pip install -r requirements-dev.txt
```

## Run the Application

From the repository root:

```text
python app.py
```

The main window opens with today's rate date in `Дата курса (ДД.ММ.ГГГГ)`, loads the
active rate snapshot in the background, populates `Из` and `В` with `MDL` and all
published BNM currencies (`CODE — Name`), and displays the actual rate date and exact
source (`Национальный банк Молдовы, bnm.md`) in the status area before conversion.
**Конвертировать** remains disabled until an amount and both currencies are provided.

## Run Automated Tests

From the repository root:

```text
python -m pytest
```

This matches the single complete test command documented in `README.md`. All HTTP
behavior is mocked, and the core suite is runnable without opening a GUI.

## End-to-End Validation Scenarios

1. **Nominal-adjusted conversion and reverse round-trip (US1)**:
   Convert MDL to a published currency (including one with `Nominal > 1`, such as
   10 or 100) and back. Expected outcome: the converted amount is shown to two decimal
   places, the effective rate is shown as `1 <source> = <rate to 4 decimals> <target>`,
   the actual rate date and `Национальный банк Молдовы, bnm.md` are visible, and the
   reverse conversion stays within propagated half-cent rounding.
2. **Cross-currency conversion and swap (US1)**:
   Convert between two non-MDL currencies, then click **Поменять валюты**. Expected
   outcome: the `Из` and `В` selections exchange places, and the conversion direction
   and effective rate reverse accordingly.
3. **Same-currency conversion (US1)**:
   Select the same currency in `Из` and `В` and click **Конвертировать**. Expected
   outcome: the entered amount is returned unchanged (to two decimal places), effective
   rate is `1.0000`, and the note `Валюты совпадают` is displayed.
4. **Prior-date fallback and no-data limit (US2)**:
   Request a weekend, holiday, or date with empty/malformed BNM XML. Expected outcome:
   up to 10 earlier calendar dates are checked sequentially; if valid rates are found,
   the actual rate date, `Национальный банк Молдовы, bnm.md`, and an explicit fallback
   message are shown. If all 11 dates have no valid rates, a clear Russian no-data
   message appears with no active snapshot or conversion result.
5. **Network failure with valid, absent, or invalid cache (US2)**:
   Simulate a network failure when a valid `~/.bnm_converter/cache.json` exists.
   Expected outcome: a Russian confirmation prompt offers the cached rates without
   loading them silently; accepting displays the cached date and source `Локальный кэш`,
   while declining leaves no active rate set. When the cache is absent or invalid, a
   clear Russian error message is displayed without crashing or showing a result.
6. **Field-level input validation (US3)**:
   Leave the amount or either currency empty and verify **Конвертировать** is disabled.
   Enter non-numeric, zero, or negative amounts, or malformed/future dates, and attempt
   to convert or load. Expected outcome: a clear Russian error appears beside the
   relevant field, any stale result is cleared, and no conversion is produced. Valid
   amounts using either `.` or `,` as decimal separator are accepted.
