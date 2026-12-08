# BNM Feed Contract

## Request

- **Source**: National Bank of Moldova official exchange rates.
- **URL pattern**:
  `https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=DD.MM.YYYY`
- **Date parameter**: Candidate rate date formatted as `DD.MM.YYYY`.
- **Request timeout**: 10 seconds per request.
- **Transport failure**: Convert network/protocol/timeout failures into `NetworkError`.

## Response Shape

The expected document has a `ValCurs` root with a `Date` attribute and zero or more
`Valute` entries. Each currency entry provides `CharCode`, `Nominal`, `Name`, and
`Value`.

| BNM field | Domain meaning | Validation |
|---|---|---|
| `ValCurs/@Date` | Actual rate date | Must be present and parse as `DD.MM.YYYY` |
| `CharCode` | Currency code | Must be present and non-empty |
| `Name` | Currency display name | Must be present and non-empty |
| `Nominal` | Number of units represented by `Value` | Must be a positive integer |
| `Value` | MDL value for `Nominal` units | Must be a positive finite decimal; comma and dot decimal separators are accepted |

For each entry, `rate_per_unit = Value / Nominal`. All resulting currency rates are
quoted against MDL. An empty `ValCurs` is `EmptyRatesError`. Malformed XML, missing
required fields, invalid numeric values, duplicate currency codes, or an invalid
response date are `InvalidResponseError`.

## Service Behavior

1. Request the user-selected date.
2. If the response is empty or invalid, treat that candidate as unavailable and try
   each earlier calendar date, up to ten earlier dates.
3. If the requested date succeeds, return status `fresh`; if an earlier date
   succeeds, return status `previous_business_day`. In both cases, use the actual
   response date in the snapshot.
4. If no valid response is found within the limit, return a no-data outcome.
5. If any request fails at the network layer, stop date lookup. When a valid cache
   exists, expose it as an explicit user-confirmation offer; do not silently use it.
6. Save each valid BNM snapshot as the last successful snapshot. Do not overwrite it
   with malformed, empty, or cached data.

## User-Visible Source

- Fresh and prior-date BNM results: `Национальный банк Молдовы, bnm.md`
- A cache result after user confirmation: `Локальный кэш`

The actual snapshot date is always displayed, and a prior-date or cache message
explicitly states that the requested date's rates were not used.
