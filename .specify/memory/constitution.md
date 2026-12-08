<!--
Sync Impact Report
Version change: unratified template to 1.0.0 (initial adoption)
Modified principles: template placeholders replaced with five concrete principles
Added sections: Technology and Data Constraints; Development Workflow and Quality Gates
Removed sections: None
Follow-up TODOs: Original ratification date is unknown.
-->

# Currency Converter Constitution

## Core Principles

### I. Separated, Testable Core
All fetching, XML parsing, conversion, input validation, and caching MUST live in a
Python package that has no GUI imports. The Tkinter GUI MUST call this package rather
than implement business logic, so core behavior can be unit-tested without a display
or network.

### II. Resilience and Clear Errors
The application MUST remain usable when network requests fail, responses are empty or
malformed, or user input is invalid. These conditions MUST be handled without crashing
the application and MUST produce a clear, Russian-language message to the user.

### III. Authoritative Rates and Transparency
The application MUST use the National Bank of Moldova (BNM) official exchange-rate
XML endpoint. Rates MUST be interpreted as quoted against MDL. The UI MUST always show
the rate date and data source, and MUST explicitly identify when fallback data is used.

### IV. Persistent Offline Support
The application MUST save the last successful response to a local file that survives
restarts. Whenever cached data is used, the UI MUST show its date. If the previous
business day's rates are used as a fallback, the user MUST be told explicitly.

### V. Tested Behavior and Russian UI
The GUI MUST use Tkinter with ttk and present its interface and user-facing messages
in Russian. Automated tests MUST use pytest, MUST mock all network access, and MUST
cover the business logic without requiring a display or live network.

## Technology and Data Constraints

- The application MUST support Python 3.10 or later.
- Runtime dependencies MUST be limited to the Python standard library. Network
  access MUST use `urllib`; XML MUST be parsed with `xml.etree.ElementTree`.
- The BNM endpoint is
  `https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=DD.MM.YYYY`,
  where the requested date uses the `DD.MM.YYYY` format.
- pytest is the only permitted development dependency.

## Development Workflow and Quality Gates

- Work MUST use separate branches for the specification, implementation, and test
  stages.
- Commits MUST have meaningful messages.
- Changes MUST reach `main` only through pull requests.
- The README MUST document one command that runs the complete test suite.
- Pull requests and reviews MUST verify compliance with this constitution and run
  the documented test command.

## Governance

This constitution governs project architecture, implementation, and review. Amendments
MUST be made in a reviewed pull request with their rationale recorded in the change.
Constitution versions follow Semantic Versioning: MAJOR for incompatible changes to
principles or governance, MINOR for new principles or materially expanded guidance,
and PATCH for clarifications and non-semantic wording changes. Every amendment MUST
update the version and last-amended date. Contributors and reviewers MUST check
changes for compliance; any exception MUST be explicit, justified, and approved in
the pull request.

**Version**: 1.0.0 | **Ratified**: TODO(RATIFICATION_DATE): original adoption date unknown | **Last Amended**: 2026-12-09
