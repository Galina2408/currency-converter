# User Interface Contract

## Main Window

The Russian-language main window contains:

- Amount field (`Сумма`).
- Source and target currency selectors (`Из`, `В`), each containing MDL and all
  currencies in the active rate snapshot, formatted as a code and name (for example,
  `USD — US Dollar`).
- Rate-date field (`Дата курса`), initially today and accepting today or an earlier
  date in `DD.MM.YYYY`.
- Swap control (`Поменять валюты`).
- Convert control (`Конвертировать`), disabled until an amount is present and both
  currencies are selected.
- Result and status areas.

## Conversion Result

For a successful conversion, show:

- Converted amount to two decimal places.
- Effective rate as `1 <source> = <rate to four decimal places> <target>`.
- Actual rate date used.
- Exact source label: `Национальный банк Молдовы, bnm.md` or `Локальный кэш`.
- A clear Russian fallback message when the actual rate date differs from the
  requested date or cached data is selected.
- The note `Валюты совпадают` when the selected currencies are the same.

No result is presented as successful when validation or rate loading fails.
Validation errors appear next to the relevant field.

## Loading and Offline Interaction

- Rate loading MUST NOT block the window's event loop.
- After each usable rate snapshot loads, the status area displays its actual date and
  exact source label, including before any conversion. A conversion result repeats
  that date and source. A cache offer is not an active snapshot; do not show cached
  data as loaded until the user accepts it.
- A network failure shows a clear Russian message. If a valid cache exists, offer the
  user a choice to use it; only an affirmative choice loads and displays cached rates.
- If no valid cached snapshot exists, explain that rates are unavailable and do not
  convert.
- An empty or malformed response follows the bounded prior-date search. If no date
  yields valid rates, show a clear no-data message.
- The date and source shown always describe the snapshot actually loaded and used,
  not merely the date requested.
