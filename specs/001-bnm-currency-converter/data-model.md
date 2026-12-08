# Data Model: BNM Currency Converter

## Domain Records

### Published Quote

| Field | Type | Rules |
|---|---|---|
| `code` | String | Required, non-empty currency code |
| `name` | String | Required, non-empty BNM display name |
| `nominal` | Positive integer | Number of units represented by the BNM value |
| `value` | `Decimal` | Positive finite MDL value for `nominal` units |

This is the parsed BNM entry. Its normalized per-unit rate is
`value / nominal`.

### Currency Rate

| Field | Type | Rules |
|---|---|---|
| `code` | String (mapping key) | Required, non-empty currency code |
| `name` | String | Required, non-empty BNM display name |
| `rate_per_unit` | `Decimal` | Finite and greater than zero; normalized as BNM `Value / Nominal` |

MDL is a synthetic conversion base with `rate_per_unit = 1`; it is always included in
both selectors and is not required to appear in the BNM feed.

### Rates Snapshot

| Field | Type | Rules |
|---|---|---|
| `date` | `date` | Actual date declared by the BNM response; used for result display and cache |
| `rates` | Mapping of code to Currency Rate | Must contain at least one valid BNM currency |

The parser reads a response's `ValCurs` date and its `Valute` entries as Published
Quotes, then normalizes them into Currency Rates for the snapshot. The snapshot's
`rates` mapping is keyed by code and stores each name and `rate_per_unit`.

### Rate Load Outcome

| Field | Type | Rules |
|---|---|---|
| `snapshot` | Rates Snapshot or absent | Present for a usable result; absent when no result is available |
| `status` | `fresh`, `previous_business_day`, `cache_offer`, `cache`, `no_data`, or `network_error` | Describes the outcome and whether user confirmation is still required |
| `source` | BNM, local cache, or absent | Determines the exact source label shown for a usable result |
| `message` | Optional Russian text | Explains prior-date fallback, network failure, cache offer, or no-data result |

Only `fresh`, `previous_business_day`, and confirmed `cache` outcomes may be used for
conversion. A `cache_offer` is not a successful load until the user accepts it.

### Conversion Request

| Field | Type | Rules |
|---|---|---|
| `amount` | `Decimal` | Finite and greater than zero |
| `from_code` | String | Must be selected from the current currency set |
| `to_code` | String | Must be selected from the current currency set |
| `requested_date` | `date` | Today or earlier; parsed from `DD.MM.YYYY` |

### Conversion Result

| Field | Type | Rules |
|---|---|---|
| `amount` | `Decimal` | Unrounded calculation result; shown rounded to two decimal places |
| `effective_rate` | `Decimal` | `rate_per_unit[from] / rate_per_unit[to]`; shown to four decimal places |
| `from_code`, `to_code` | Strings | Match the conversion request |
| `rate_date` | `date` | Actual snapshot date, not necessarily the requested date |
| `source` | BNM or local cache | Maps to the required Russian source label |
| `note` | Optional Russian text | Includes "Валюты совпадают" for same-currency conversion |

## Persistence

The single cache record contains the snapshot date and each currency code, name, and
per-unit rate as decimal strings. The cache file is
`Path.home() / ".bnm_converter" / "cache.json"`. Only a valid BNM snapshot is saved;
selecting the cache does not replace it.

## Validation and State Transitions

- Amount parsing accepts one decimal separator, comma or dot. Empty, malformed,
  non-finite, zero, and negative amounts raise `ValidationError` with a Russian
  message.
- Date parsing requires `DD.MM.YYYY`; invalid and future dates raise
  `ValidationError` with a Russian message.
- A request first loads the selected date. Empty or malformed rate data advances to
  earlier dates, through ten earlier calendar dates. The first valid snapshot is
  returned with `fresh` or `previous_business_day` status.
- A network failure stops the lookup. If the cache is valid, the outcome offers it
  for confirmation; acceptance yields a `cache` result with the cached date. A
  rejected offer, invalid cache, or exhausted prior-date search yields no usable
  snapshot and a clear message.
- MDL-to-MDL and same-currency conversions use the identity rate of one. Same-
  currency results preserve the input amount before display rounding.
- For any pair, the unrounded converted amount is `amount * rate_per_unit[from] /
  rate_per_unit[to]`. The displayed amount uses nearest-cent rounding; the displayed
  effective rate uses four decimal places.
