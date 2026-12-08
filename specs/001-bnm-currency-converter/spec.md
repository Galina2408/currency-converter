# Feature Specification: BNM Currency Converter

**Feature Branch**: `Not created (no before_specify hook configured)`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: "Desktop GUI currency converter using the National Bank of Moldova (BNM) official exchange rates, with amount and currency selection, date selection, conversion and swap controls, transparent rate/source display, offline cache, bounded previous-date fallback, and input validation. Charts, history, accounts, and currencies not published by BNM are out of scope."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Convert an Amount (Priority: P1)

As a user, I want to convert a positive amount between MDL and currencies published by
BNM so I can see the equivalent amount using an official rate.

**Why this priority**: Accurate currency conversion is the application's primary value.

**Independent Test**: Select two currencies from an available rate set, enter a valid
amount, and convert. Confirm the result, effective rate, rate date, and source are
visible and match an independently calculated expected result.

**Acceptance Scenarios**:

1. **Given** a usable rate set and two selected currencies, **When** I enter a positive
   amount and convert, **Then** I see the converted amount rounded to two decimal
   places, the effective rate rounded to four decimal places, the actual rate date,
   and the data source.
2. **Given** a rate set containing multiple currencies, **When** I open either
   currency selector, **Then** I can select MDL and every currency in that set, shown
   as a code and name such as "USD — US Dollar".
3. **Given** the main window is opened, **When** it is first displayed, **Then** the
   rate-date field shows today; I can also select an earlier date in `DD.MM.YYYY`
   format.
4. **Given** currencies that are both quoted against MDL, **When** I convert between
   them, **Then** the result is calculated through MDL and is correct in either
   direction.
5. **Given** the same currency is selected as both source and target, **When** I
   convert, **Then** the result equals the entered amount and includes the note
   "Валюты совпадают".
6. **Given** a valid rate set, **When** I swap the selected currencies, **Then** the
   source and target selections exchange places.

---

### User Story 2 - Choose a Rate Date and Handle Unavailable Rates (Priority: P2)

As a user, I want to choose a rate date and understand when the application uses a
different date or saved data so I can make an informed conversion.

**Why this priority**: Published rates can be unavailable for weekends, holidays, or
network interruptions, and the date affects the result.

**Independent Test**: Request a date with no published rate, then test a network
failure with and without a saved rate set. Confirm the selected fallback, its date,
and its source are clearly shown.

**Acceptance Scenarios**:

1. **Given** a date with published rates, **When** I request that date, **Then** the
   application uses those rates and displays that date and the BNM source.
2. **Given** a requested date with no published rates, **When** rates are unavailable
   for that date, **Then** the application checks earlier calendar dates one by one,
   uses the first available rate within the 10-day limit, and explicitly displays the
   actual rate date.
3. **Given** no rate is found within the fallback limit, **When** I request a
   conversion, **Then** I see a clear no-data message and no conversion is presented.
4. **Given** a network failure and a saved rate set, **When** the application offers
   the saved rates, **Then** I can choose to use them and see their date and the source
   "Локальный кэш".
5. **Given** a network failure and no saved rate set, **When** I request rates,
   **Then** I see a clear message and the application remains usable.
6. **Given** a malformed or unexpected response for a date, **When** rates are
   requested, **Then** it is treated as unavailable data, the application does not
   crash, and any fallback or no-data outcome is clearly reported.

---

### User Story 3 - Enter and Correct Conversion Details (Priority: P3)

As a user, I want invalid amounts and dates identified beside the relevant field so I
can correct them without receiving a misleading result.

**Why this priority**: Clear validation prevents accidental or invalid conversions.

**Independent Test**: Submit empty, non-numeric, zero, and negative amounts, then
submit malformed and future dates. Confirm each error is shown near its field and no
conversion result is produced.

**Acceptance Scenarios**:

1. **Given** an empty, non-numeric, zero, or negative amount, **When** I attempt to
   convert, **Then** a clear error appears near the amount field and no conversion is
   produced.
2. **Given** an amount using a comma or a dot as its decimal separator, **When** I
   convert, **Then** the amount is accepted and interpreted as a decimal value.
3. **Given** an invalid or future rate date, **When** I request rates, **Then** a
   clear error appears near the date field and no conversion is produced.
4. **Given** the amount or either currency is missing, **When** I view the Convert
   control, **Then** it is disabled until all three values are provided.
5. **Given** the application is open, **When** I read its controls or a validation
   message, **Then** the interface and message are in Russian.

### Edge Cases

- No published rate is available for the requested date or any of the ten earlier
  calendar dates.
- A response is empty, malformed, or missing required currency information.
- A saved rate set is unavailable, invalid, or cannot be used after a network failure.
- A currency available for one rate date is not present in the rate set used for the
  requested conversion.
- The same currency is selected for both sides.
- The amount contains a comma decimal separator, excess decimal places, or invalid
  characters.
- The user enters a date that is malformed or later than today.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The application MUST provide a main window with an amount field, source
  and target currency selectors, a rate-date field, Swap and Convert controls, and a
  result area.
- **FR-002**: Each currency selector MUST contain MDL and every currency in the
  available BNM rate set. Currency options MUST be displayed as a code and name, such
  as "USD — US Dollar".
- **FR-003**: The rate-date field MUST default to today and allow the user to request
  today or an earlier date in `DD.MM.YYYY` format.
- **FR-004**: The Swap control MUST exchange the source and target currencies.
- **FR-005**: Convert MUST remain disabled until an amount is entered and both
  currencies are selected.
- **FR-006**: The application MUST accept positive decimal amounts using either a
  comma or a dot as the decimal separator. Empty values, letters, zero, and negative
  values MUST be rejected with a clear error near the amount field, and no conversion
  result may be produced for them.
- **FR-007**: The application MUST reject malformed and future dates with a clear
  error near the date field and MUST NOT present a conversion for an invalid date.
- **FR-008**: The application MUST interpret each published currency quote using its
  nominal amount, so the rate for one currency unit is the published value divided by
  its nominal.
- **FR-009**: The application MUST correctly convert from any available currency to
  MDL, from MDL to any available currency, and between two non-MDL currencies using
  their MDL quotes.
- **FR-010**: The result area MUST show the converted amount to two decimal places and
  the effective rate as one unit of the source currency equal to the corresponding
  amount of the target currency, to four decimal places.
- **FR-011**: A same-currency conversion MUST succeed, return the entered amount
  unchanged, and show "Валюты совпадают".
- **FR-012**: Whenever a usable rate set is loaded, the status area MUST show its
  actual date and applicable source, including before any conversion. The result MUST
  repeat the actual date and source used. For online rates, the source MUST be
  "Национальный банк Молдовы, bnm.md"; for saved rates, it MUST be "Локальный кэш".
  If no usable rate set exists, the application MUST show an availability message and
  MUST NOT imply that a date or source is active.
- **FR-013**: When no rate is published for the requested date, the application MUST
  check earlier calendar dates one by one, up to 10 earlier dates, and use the first
  available valid rate set. It MUST explicitly tell the user that an earlier date is
  being used and show that actual date.
- **FR-014**: If no valid rate set is found within the fallback limit, the application
  MUST show a clear no-data message and MUST NOT show a conversion as successful.
- **FR-015**: If a network failure occurs, the application MUST show a clear message.
  When a saved valid rate set exists, it MUST offer the user the choice to use it and
  MUST show its date if selected.
- **FR-016**: Empty, malformed, or unexpected rate data MUST be handled without
  crashing. Such data MUST be treated as unavailable for that date, with an explicit
  fallback or no-data message.
- **FR-017**: The application MUST save the last successful BNM rate set together
  with its actual date so it remains available after the application is closed and
  restarted.
- **FR-018**: The application MUST present its interface and user-facing messages in
  Russian.
- **FR-019**: The application MUST obtain the rate set for the selected date when the
  main window opens and when the user changes the selected date, so the currency
  selectors can show the currencies available for that date.
- **FR-020**: An unreadable or invalid saved rate set MUST be treated as unavailable;
  the application MUST show a clear message and MUST NOT crash or present it as valid.

### Key Entities *(include if feature involves data)*

- **Currency**: A currency code and display name, including MDL and currencies
  published in a rate set.
- **Rate Set**: The collection of published currency quotes for an actual rate date,
  including each quote's nominal amount and value, and whether it came from BNM or the
  local cache.
- **Conversion Request**: The amount, source currency, target currency, and requested
  rate date supplied by the user.
- **Conversion Result**: The converted amount, effective source-to-target rate, actual
  rate date, data source, and any note or fallback message.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For every currency in a valid available rate set, the user can select
  that currency and MDL and complete conversions in both directions.
- **SC-002**: For all supported currency pairs, displayed results rounded to cents
  equal the independently calculated result rounded to cents using the published
  nominal-adjusted rates.
- **SC-003**: Converting an amount to another currency and back returns an amount
  whose difference from the original does not exceed the combined maximum rounding
  error: half a cent in the original currency plus half a cent in the converted
  currency translated back at the reverse effective rate.
- **SC-004**: In every tested fallback case, the displayed rate date is the actual
  date used, and the user can identify whether the data came from BNM or the local
  cache.
- **SC-005**: A valid saved rate set remains usable after closing and reopening the
  application, including when a new network request fails.
- **SC-006**: Every tested invalid amount or date is rejected with a nearby Russian
  error message, and no conversion result is presented.

## Assumptions

- "Today" means the user's local calendar date.
- The 10-day fallback limit means up to 10 earlier calendar dates, excluding the
  originally requested date. The first valid earlier rate set is used.
- If an earlier-date lookup encounters malformed data, that date is treated as
  unavailable and the bounded lookup continues. A network failure instead triggers
  the offline-cache offer.
- The user must confirm before saved rates are used after a network failure.
- Rates are requested for the selected date when the main window opens and when the
  user changes that date; this lets the application populate the currency selectors.
- The amount is rounded to the nearest hundredth for display; calculations use the
  unrounded effective rates before the displayed result is rounded.
- If the requested rate set does not include a selected currency, the application
  explains that the currency is unavailable for that date and does not silently
  substitute a different currency.
- The application depends on BNM publishing accessible official rates. No conversion
  can use a new online rate when BNM is unreachable and no usable saved rate exists.
