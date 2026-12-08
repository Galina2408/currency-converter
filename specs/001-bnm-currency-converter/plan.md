# Implementation Plan: BNM Currency Converter

**Branch**: `specs` (current stage branch; feature identifier: `001-bnm-currency-converter`) | **Date**: 2026-12-09 | **Spec**: [spec.md](./spec.md)

**Input**: Technical plan supplied by the user for a Python desktop application using
Tkinter/ttk, a standard-library core, the BNM XML feed, persistent JSON caching, and
pytest.

## Summary

Build a Russian-language desktop currency converter around an independently testable
`converter` package. The package will fetch and parse official BNM rates, normalize
nominal-based quotes, validate user inputs, calculate conversions with `Decimal`,
search up to ten earlier dates when rates are unavailable, and persist the last
successful BNM snapshot. The GUI will remain responsive during network work and will
show the actual rate date, source, and any fallback in a persistent status area after
each usable snapshot loads, including before a conversion; the result repeats them.

## Technical Context

**Language/Version**: Python 3.10+

**Primary Dependencies**: Python standard library only at runtime (`urllib.request`,
`xml.etree.ElementTree`, `json`, `decimal`, `datetime`, `pathlib`, `threading`, and
related standard modules); pytest for development and tests.

**Storage**: One JSON snapshot at `~/.bnm_converter/cache.json`, including its actual
rate date. Decimal values are serialized as strings.

**Testing**: `python -m pytest`. All network access in tests is mocked; core tests do
not require a display.

**Target Platform**: Desktop environments supported by Python 3.10+ and Tkinter/ttk.

**Project Type**: Desktop application with a GUI-independent business-logic package.

**Performance Goals**: Each BNM request has a 10-second timeout. The requested date
plus up to ten earlier dates may be checked sequentially; this work runs outside the
Tk event loop so the window remains responsive.

**Constraints**: No third-party runtime dependencies. Use the official BNM rates,
normalize `Value / Nominal`, reject invalid/future dates and non-positive amounts,
show amounts to two decimals and rates to four decimals, and use only Russian UI
messages. Empty or malformed rate data is unavailable data; network failures offer
the user an explicit choice to use valid cached data.

**Scale/Scope**: One desktop user, one current rate snapshot in the local cache, and
all currencies published in the selected BNM rate set. Charts, history, accounts, and
currencies not published by BNM are excluded.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### Pre-research gate

| Constitution requirement | Plan alignment | Status |
|---|---|---|
| Business logic is in a package without GUI imports | `converter/` owns network, parsing, conversion, validation, and caching; `app.py` owns Tkinter | PASS |
| Standard-library runtime and required BNM source | Runtime uses the specified standard modules and the official BNM feed | PASS |
| Failures and invalid input are handled visibly | Domain errors and localized messages cover network, data, cache, and validation failures | PASS |
| Offline data is persistent and dated | The last valid BNM snapshot and its date are saved locally; cache use is explicit | PASS |
| Testing is display-independent and network-mocked | Core tests use pytest and mocked client/network boundaries | PASS |
| Stage branches, meaningful commits, PR-only merges | Work remains on the current `specs` stage branch; implementation and test stages use their own branches and merge through PRs | PASS |

No unresolved technical decisions block research or design.

## Phase 0: Research

Research decisions and sources are recorded in [research.md](./research.md). The main
specification-to-technical-plan reconciliation is that malformed responses, like empty
rate lists, advance the bounded prior-date search; network failures instead stop the
search and present an opt-in cache offer.

## Phase 1: Design & Contracts

- [data-model.md](./data-model.md) defines rates, snapshots, requests, results,
  persistence, validation, and load-state transitions.
- [contracts/bnm-feed.md](./contracts/bnm-feed.md) defines the BNM request, response,
  parsing, and fallback contract.
- [contracts/user-interface.md](./contracts/user-interface.md) defines the user-facing
  controls, result, status, and error behavior.
- [quickstart.md](./quickstart.md) gives setup, run, and end-to-end validation steps.

### Post-design constitution gate

The design keeps all business logic and cache behavior in the GUI-free package, uses
only the allowed runtime stack, makes the loaded snapshot's date and source visible
before conversion and makes fallback dates explicit, and tests the core without live
network or display. It preserves the required stage-branch and PR workflow. **PASS**;
no constitution exceptions or complexity justifications are needed.

## Project Structure

### Documentation (this feature)

```text
specs/001-bnm-currency-converter/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/
    ├── bnm-feed.md
    └── user-interface.md
```

### Source Code (repository root)

```text
app.py
converter/
├── __init__.py
├── models.py
├── bnm_client.py
├── parser.py
├── rates_service.py
├── cache.py
├── conversion.py
└── validation.py
tests/
├── test_bnm_client.py
├── test_parser.py
├── test_rates_service.py
├── test_cache.py
├── test_conversion.py
└── test_validation.py
requirements-dev.txt
README.md
```

**Structure Decision**: Use the user-proposed single desktop project layout. `app.py`
is the only GUI entry point; all business logic and domain models live under
`converter/`. Tests are grouped by core module. `requirements-dev.txt` contains only
pytest; runtime needs no package installation. Update `README.md` with the application
run command and the single complete test command, `python -m pytest`.
