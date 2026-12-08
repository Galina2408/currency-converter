# Research: BNM Currency Converter

## Decisions

### Rate lookup and response failures

**Decision**: For each candidate date, treat both an empty BNM rate list and a
malformed or unexpected response as unavailable data and continue to the next earlier
calendar date, up to ten earlier dates. A network failure stops date lookup and
returns an explicit cache-availability outcome; the GUI asks before using the cache.

**Rationale**: The specification requires malformed data to be handled like no data
and requires an explicit user choice before cached rates are used. This refines the
technical outline, which named only `EmptyRatesError` for the date search and said to
fall back to cache on `NetworkError`.

**Alternatives considered**: Treat malformed data as a fatal error, or silently use
the cache for any unavailable rate. Both conflict with the specification's
malformed-as-no-data behavior or its explicit cache-consent requirement.

### Decimal rates and display rounding

**Decision**: Parse BNM numeric strings directly into `Decimal`; calculate the
per-unit rate as `Value / Nominal`, keep calculations unrounded until presentation,
then quantize the amount to 0.01 and the effective rate to 0.0001 using
`ROUND_HALF_UP`.

**Rationale**: Decimal represents decimal values exactly and exposes explicit
rounding modes. The chosen display behavior matches the specification's
nearest-hundredth amount assumption and gives deterministic ties.

**Alternatives considered**: Binary floating point can introduce representation error
in decimal monetary inputs. Leaving the rounding mode implicit makes tie behavior
dependent on the active decimal context.

### GUI and background rate loading

**Decision**: Run network and cache operations in a worker thread. Deliver completed
outcomes to the Tk event loop with `root.after`; only the GUI thread updates widgets or
shows dialogs. Associate each load with a request generation so a late response for
an older date cannot overwrite a newer selection.

**Rationale**: Tkinter's interface updates depend on the event loop, and the feature
requires the window to remain responsive during requests. Returning results to the
event loop also keeps user prompts and widget access in one thread.

**Alternatives considered**: Performing network work in a button or date-change
callback blocks the event loop. Updating widgets directly from a worker couples
network completion to Tk's threading behavior.

### Persistent cache format

**Decision**: Store one validated snapshot as JSON under the user's home directory.
Serialize Decimal values as strings. Write a temporary sibling file and replace the
cache file after the write succeeds. Treat malformed or unreadable cache data as
unavailable, report that state to the user, and do not crash.

**Rationale**: JSON is inspectable and supports the requested local persistence.
String-form decimals preserve their exact values. Replacing a completed temporary
file avoids leaving a partially written cache as the only saved copy.

**Alternatives considered**: Floating-point JSON numbers risk losing decimal
precision. Rewriting the target directly can leave a truncated file if a write fails.

### Test isolation

**Decision**: Inject or mock the HTTP client at the service boundary; separately
mock `urllib.request.urlopen` in client tests. Use pytest temporary directories for
cache tests. Keep all core tests independent of Tk and a live BNM service.

**Rationale**: pytest's monkeypatch support is designed for safely replacing global
network-related attributes, and temporary directories isolate filesystem tests.
This follows the constitution's display-independent, always-mocked network rule.

**Alternatives considered**: Live-network tests are unreliable and violate the
project's testing constraint. Shared real cache paths can leak state between tests.

## Source References

- Python `urllib.request.urlopen` timeout and network exceptions:
  [urllib.request](https://docs.python.org/3/library/urllib.request.html#urllib.request.urlopen)
- Python XML parsing API and parsing guidance:
  [xml.etree.ElementTree](https://docs.python.org/3/library/xml.etree.elementtree.html)
- Python decimal precision and rounding modes:
  [decimal](https://docs.python.org/3/library/decimal.html)
- Tkinter widgets, event loop, and threading model:
  [tkinter](https://docs.python.org/3/library/tkinter.html#threading-model)
- Python JSON serialization:
  [json](https://docs.python.org/3/library/json.html)
- Atomic replacement operation for completed cache files:
  [os.replace](https://docs.python.org/3/library/os.html#os.replace)
- pytest network mocking:
  [monkeypatch](https://docs.pytest.org/en/stable/how-to/monkeypatch.html)
- pytest isolated temporary directories:
  [tmp_path](https://docs.pytest.org/en/stable/how-to/tmp_path.html)
