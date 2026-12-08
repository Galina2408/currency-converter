---
description: "Task list for BNM Currency Converter"
---

# Tasks: BNM Currency Converter

**Input**: Design documents from `specs/001-bnm-currency-converter/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, and
`contracts/`.

**Tests**: Required by the project constitution and design. Write core unit tests
before the corresponding core modules; mock all network access and keep core tests
independent of a display.

**Organization**: Shared core tests and modules are foundational prerequisites.
Story-specific GUI work then follows the priorities in `spec.md`.

**Git workflow**: Keep the specification, implementation, and test stages on their
own branches; use meaningful commits and merge to `main` only through pull requests.
When executing this task list, preserve the implementation/test stage branch
separation defined in `plan.md`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Tasks use different files and have no dependency on unfinished work.
- **[Story]**: User-story label (`US1`, `US2`, or `US3`); omitted for setup,
  foundational, and polish tasks.
- Every task names the file it creates or changes.

## Phase 1: Setup

**Purpose**: Establish the runtime-free project structure and test dependency.

- [X] T001 [P] Add pytest as the only development dependency in `requirements-dev.txt`.
- [X] T002 [P] Create the GUI-independent package initializer in `converter/__init__.py`.

**Checkpoint**: The package and test runner can be initialized without adding runtime
dependencies.

---

## Phase 2: Foundational Core and Tests

**Purpose**: Write mocked core tests, then implement every shared business-logic module
before creating the GUI.

**Test-first order**: T003-T008 define the expected behavior before the implementation
tasks. Run them after their matching modules are implemented; no test may use live
network access.

### Core tests (write first)

- [ ] T003 [P] Add mocked URL, 10-second timeout, and network-failure tests for
  `converter/bnm_client.py` in `tests/test_bnm_client.py`.
- [ ] T004 [P] Add XML, decimal-comma, nominal normalization, empty-response, and
  malformed-response tests for `converter/parser.py` in `tests/test_parser.py`;
  use `data-model.md`'s `Published Quote.code`, `Published Quote.name`,
  `Published Quote.nominal`, `Published Quote.value`, `Currency Rate.rate_per_unit`,
  `Rates Snapshot.date`, and `Rates Snapshot.rates` as the canonical field rules.
- [ ] T005 [P] Add table-driven MDL-direction, every supported currency-pair,
  reverse-conversion, and same-currency tests for `converter/conversion.py` in
  `tests/test_conversion.py`. Compare displayed cent-rounded results with independent
  Decimal calculations using nominal-adjusted rates; assert the round-trip bound in
  SC-003 for every tested pair; use
  `data-model.md`'s `Currency Rate.rate_per_unit`, `Conversion Request.amount`,
  `Conversion Request.from_code`, `Conversion Request.to_code`,
  `Conversion Result.amount`, `Conversion Result.effective_rate`, and
  `Conversion Result.note` as the canonical field rules.
- [ ] T006 [P] Add comma/dot amount, invalid amount, malformed date, and future-date
  tests for `converter/validation.py` in `tests/test_validation.py`; use
  `data-model.md`'s `Conversion Request.amount` and
  `Conversion Request.requested_date` as the canonical field rules.
- [ ] T007 [P] Add cache persistence, decimal-string round-trip, and invalid-cache
  tests for `converter/cache.py` in `tests/test_cache.py`; use
  `data-model.md`'s `Rates Snapshot.date`, `Currency Rate.code`,
  `Currency Rate.name`, and `Currency Rate.rate_per_unit` as the canonical field
  rules.
- [ ] T008 [P] Add mocked empty/malformed-date search and ten-earlier-date limit
  tests for `converter/rates_service.py` in `tests/test_rates_service.py`; assert
  exhausted lookup returns `no_data` with no snapshot, network failure with a valid
  cache returns a cache offer, and network failure with absent or invalid cache
  returns a network-error outcome with no snapshot; use `data-model.md`'s
  `Rate Load Outcome.status`, `Rate Load Outcome.snapshot`, `Rate Load Outcome.source`,
  `Rate Load Outcome.message`, and `Rates Snapshot.date` as the canonical field
  rules.

### Core implementation (all complete before `app.py`)

- [X] T009 [P] Implement domain records and status values in `converter/models.py`.
  Apply the canonical field rules from `data-model.md`: `Published Quote.code`,
  `Published Quote.name`, `Published Quote.nominal`, `Published Quote.value`;
  `Currency Rate.code`, `Currency Rate.name`, `Currency Rate.rate_per_unit`;
  `Rates Snapshot.date`, `Rates Snapshot.rates`; `Rate Load Outcome.snapshot`,
  `Rate Load Outcome.status`, `Rate Load Outcome.source`, `Rate Load Outcome.message`;
  `Conversion Request.amount`, `Conversion Request.from_code`,
  `Conversion Request.to_code`, `Conversion Request.requested_date`;
  `Conversion Result.amount`, `Conversion Result.effective_rate`,
  `Conversion Result.from_code`, `Conversion Result.to_code`,
  `Conversion Result.rate_date`, `Conversion Result.source`, and
  `Conversion Result.note`.
- [X] T010 [P] Implement BNM URL construction, XML download with a 10-second timeout,
  and conversion of transport failures to `NetworkError` in
  `converter/bnm_client.py`, following `contracts/bnm-feed.md`.
- [X] T011 [P] Implement XML parsing and `EmptyRatesError`/`InvalidResponseError` handling
  in `converter/parser.py`; normalize each published quote into its per-unit rate
  using `data-model.md`'s `Published Quote.value`, `Published Quote.nominal`,
  `Currency Rate.rate_per_unit`, `Rates Snapshot.date`, and `Rates Snapshot.rates`.
- [X] T012 [P] Implement `Decimal` conversion through MDL, identity conversion for
  same currencies, and two-/four-decimal presentation helpers in
  `converter/conversion.py`; follow `data-model.md`'s
  `Currency Rate.rate_per_unit`, `Conversion Request.amount`,
  `Conversion Request.from_code`, `Conversion Request.to_code`,
  `Conversion Result.amount`, `Conversion Result.effective_rate`, and
  `Conversion Result.note`.
- [X] T013 [P] Implement positive-amount parsing and `DD.MM.YYYY` date validation
  with Russian `ValidationError` messages in `converter/validation.py`; follow
  `data-model.md`'s `Conversion Request.amount` and
  `Conversion Request.requested_date`.
- [X] T014 [P] Implement JSON snapshot load/save at the user's
  `~/.bnm_converter/cache.json` path, serializing decimals as strings and treating
  invalid cache data as unavailable, in `converter/cache.py`; follow
  `data-model.md`'s `Rates Snapshot.date`, `Currency Rate.code`,
  `Currency Rate.name`, and `Currency Rate.rate_per_unit`.
- [X] T015 Implement requested-date lookup, up to ten earlier dates for empty or
  invalid data, and network-error cache offers that require user confirmation in
  `converter/rates_service.py`; follow `data-model.md`'s
  `Rate Load Outcome.status`, `Rate Load Outcome.snapshot`, `Rate Load Outcome.source`,
  `Rate Load Outcome.message`, and `Rates Snapshot.date`.

**Checkpoint**: All business logic and its unit tests exist in `converter/` and
`tests/`; no GUI module exists yet. The core suite runs with mocked network access and
without a display.

**Foundation test mapping**: T003-T005 support User Story 1; T007-T008 support User
Story 2; T006 supports User Story 3. T004-T008 cite the canonical field rules they
exercise.

---

## Phase 3: User Story 1 - Convert an Amount (Priority: P1) 🎯 MVP

**Goal**: Let the user select currencies, enter an amount, swap directions, and see an
accurate conversion using the selected rate set.

**Independent Test**: Run `tests/test_bnm_client.py`, `tests/test_parser.py`, and
`tests/test_conversion.py`; launch `app.py` with an available rate set and verify the
currency options, swap control, amount, effective rate, actual date, source, and
same-currency note against `contracts/user-interface.md`.

### Implementation for User Story 1

- [X] T016 [US1] Create the Russian Tkinter/ttk main-window controls in `app.py`:
  amount field; From/To selectors containing MDL and every currency in the active
  snapshot, formatted as `CODE — Name`; a rate-date field defaulting to the user's
  local today and accepting today or an earlier `DD.MM.YYYY` date; Swap and Convert
  controls; and the required disabled state. Follow `contracts/user-interface.md`
  and `data-model.md`'s `Rates Snapshot.rates`,
  `Conversion Request.amount`, `Conversion Request.from_code`,
  `Conversion Request.to_code`, and `Conversion Request.requested_date`.
- [X] T017 [US1] Load rates at startup and when the date changes using a worker
  thread, return outcomes through `root.after`, populate selectors with each
  currency's code and name, update a persistent status area with the actual rate date
  and exact source label after every usable load (before any conversion), and ignore
  stale request results in `app.py`; follow `contracts/user-interface.md` and
  `data-model.md`'s
  `Rate Load Outcome.status`, `Rate Load Outcome.snapshot`,
  `Rate Load Outcome.source`, `Rate Load Outcome.message`, `Rates Snapshot.date`,
  and `Rates Snapshot.rates`.
- [X] T018 [US1] Wire Swap and Convert to the core conversion service and display the
  two-decimal result, four-decimal effective rate, actual date, exact source label
  (`Национальный банк Молдовы, bnm.md` or `Локальный кэш`), and same-currency note
  in `app.py`; follow `contracts/user-interface.md` and `data-model.md`'s
  `Conversion Result.amount`, `Conversion Result.effective_rate`,
  `Conversion Result.from_code`, `Conversion Result.to_code`,
  `Conversion Result.rate_date`, `Conversion Result.source`, and
  `Conversion Result.note`.

**Checkpoint**: User Story 1 works with an available online rate set; the window stays
responsive while rates load.

---

## Phase 4: User Story 2 - Choose a Rate Date and Handle Unavailable Rates (Priority: P2)

**Goal**: Make prior-date fallback and offline-cache use visible and user-controlled.

**Independent Test**: Run `tests/test_cache.py` and `tests/test_rates_service.py` with
mocked responses. Verify empty and malformed dates search no more than ten earlier
dates, and a network failure offers—but does not automatically use—the dated cache.

### Implementation for User Story 2

- [X] T019 [US2] Show an explicit prior-date fallback message and the actual rate date
  returned by the service in `app.py`; follow `data-model.md`'s
  `Rate Load Outcome.status`, `Rate Load Outcome.message`,
  `Conversion Result.rate_date`, and `Conversion Result.source`.
- [X] T020 [US2] On network failure, show a Russian cache-use confirmation; use the
  cached snapshot only after acceptance, show `Локальный кэш` and its actual date,
  and show a no-cache message without a result otherwise in `app.py`; follow
  `data-model.md`'s `Rate Load Outcome.status`, `Rate Load Outcome.snapshot`,
  `Rate Load Outcome.source`, `Rate Load Outcome.message`,
  `Conversion Result.rate_date`, and `Conversion Result.source`.

**Checkpoint**: Empty/malformed data, bounded date fallback, network failure, valid
cache, and unavailable cache all produce the specified result or clear message.

---

## Phase 5: User Story 3 - Enter and Correct Conversion Details (Priority: P3)

**Goal**: Prevent invalid amounts and dates from producing a conversion and show
Russian errors beside the relevant field.

**Independent Test**: Run `tests/test_validation.py`; in `app.py`, try empty, text,
zero, negative, comma-decimal, dot-decimal, malformed-date, and future-date inputs.
Confirm invalid entries show a nearby error and no result.

### Implementation for User Story 3

- [X] T021 [US3] Connect amount/date validation to the fields, display localized
  field-level errors, clear stale results after invalid input, and prevent invalid
  conversion in `app.py`; follow `data-model.md`'s
  `Conversion Request.amount`, `Conversion Request.requested_date`,
  `Conversion Request.from_code`, and `Conversion Request.to_code`.

**Checkpoint**: Invalid values are rejected visibly; valid comma and dot decimal
amounts remain accepted.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Document launch and test commands and complete end-to-end verification.

- [X] T022 [P] Document Python setup, `python app.py`, and the single complete test
  command `python -m pytest` in `README.md`.
- [X] T023 Update `specs/001-bnm-currency-converter/quickstart.md` with the final
  setup steps and expected outcomes for all acceptance scenarios; verify its run and
  test commands against `README.md`.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies; T001 and T002 can run in parallel.
- **Foundational (Phase 2)**: Depends on Setup. Write T003-T008 first; these
  independent test files can be authored in parallel. Implement T009-T014 after the
  tests exist. T015 depends on the client, parser, and cache modules. This phase
  blocks all GUI stories.
- **User Story 1 (Phase 3)**: Depends on Phase 2. T016-T018 are sequential because
  they extend the same `app.py` file.
- **User Story 2 (Phase 4)**: Depends on User Story 1's rate-loading UI and Phase 2's
  service/cache. T019-T020 are sequential changes to `app.py`.
- **User Story 3 (Phase 5)**: Depends on User Story 1's fields and User Story 2's
  preceding `app.py` changes; T021 extends that same file.
- **Polish (Phase 6)**: Depends on all three user stories.

### User Story Dependencies

```text
Phase 1 Setup
    ↓
Phase 2 Foundational core and tests
    ↓
US1 P1: main conversion UI
    ↓
US2 P2: date fallback and cache choice UI
    ↓
US3 P3: field-level validation UI
    ↓
Polish: README and quickstart verification
```

The shared core supports each story, and the story-specific GUI work modifies the same
`app.py`; therefore story phases are intentionally ordered rather than run in
parallel.

### Parallel Opportunities

- T001 and T002 can run in parallel.
- T003-T008 can be authored in parallel because each targets a distinct test file.
- T009, T010, and T013 can run in parallel after the core tests are written. After
  T009 is complete, T011, T012, and T014 can run in parallel because they modify
  distinct files; T015 waits for T010, T011, and T014.
- For User Story 1, T003-T005 are parallelizable core-test work; T016-T018 remain
  sequential.
- For User Story 2, T007-T008 are parallelizable core-test work; T019-T020 remain
  sequential.
- User Story 3 has one validation-test file (T006) and one GUI integration task.

## Parallel Examples

### User Story 1

```text
In Phase 2, author T003, T004, and T005 together:
Task: Add mocked BNM client tests in tests/test_bnm_client.py
Task: Add response parsing tests in tests/test_parser.py
Task: Add conversion math tests in tests/test_conversion.py

After T009, implement T011, T012, and T014 in parallel:
Task: Implement parser in converter/parser.py
Task: Implement conversion in converter/conversion.py
Task: Implement cache in converter/cache.py
```

### User Story 2

```text
In Phase 2, author T007 and T008 together:
Task: Add cache tests in tests/test_cache.py
Task: Add rates-service tests in tests/test_rates_service.py

The corresponding core modules converter/cache.py and converter/rates_service.py
must be complete before the US2 UI tasks T019-T020.
```

### User Story 3

```text
In Phase 2, author the validation test independently:
Task: Add input/date validation tests in tests/test_validation.py

Implement converter/validation.py before the GUI task T021.
```

## Implementation Strategy

### MVP First (User Story 1)

1. Complete Setup and the shared core/test foundation.
2. Complete User Story 1 and verify normal online conversion, swap, and same-currency
   behavior independently.
3. Stop at the US1 checkpoint for an MVP demonstration.
4. Add User Story 2 for transparent prior-date and offline-cache behavior.
5. Add User Story 3 for field-level validation feedback.

The shared foundation includes the planned cache, rates service, and validation core
because the requested architecture requires all business logic to exist before the
GUI. The MVP UI exposes the P1 conversion journey; P2 and P3 user-facing flows follow
in their own phases.

### Incremental Delivery

- Setup and foundational core → testable GUI-independent business logic.
- US1 → working conversion UI using online rates.
- US2 → explicit date fallback and confirmed offline-cache use.
- US3 → localized amount/date validation in the GUI.
- Polish → documented commands and verified acceptance scenarios.

## Notes

- Every task begins with an unchecked checkbox and sequential ID.
- `[P]` is used only when files are distinct and dependencies are complete.
- Story labels appear only in user-story phases.
- Core module tasks precede all GUI tasks, as requested.
- All network tests use mocks; no task may require live BNM access for the unit suite.
