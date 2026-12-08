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

The main window displays today's rate date. Select currencies, enter a positive
amount, and choose **Конвертировать**. Confirm that the actual rate date, effective
rate, and source are visible.

## Run Automated Tests

From the repository root:

```text
python -m pytest
```

All HTTP behavior is mocked. The core suite is runnable without opening a GUI.

## End-to-End Validation Scenarios

1. Convert MDL to a published currency and back; compare the rounded results with the
   nominal-adjusted rates and confirm reverse conversion stays within propagated
   two-decimal rounding.
2. Convert between two non-MDL currencies and swap the selections; verify the
   direction and effective rate reverse.
3. Select the same currency twice; verify an unchanged amount and
   `Валюты совпадают`.
4. Request a date with no published rate; verify the first available earlier date
   within the ten-day limit is shown explicitly.
5. Simulate a network failure with a valid cache; verify the user is asked before
   cached data is used and that its date and `Локальный кэш` source are displayed.
6. Submit invalid amounts and dates; verify nearby Russian errors and no conversion
   result.
