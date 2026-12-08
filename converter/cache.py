"""Persistent JSON cache for the last valid BNM exchange-rate snapshot."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import tempfile
from typing import Optional

from converter.models import CurrencyRate, RatesSnapshot


def get_default_cache_path() -> Path:
    """Return the default user cache path ``~/.bnm_converter/cache.json``."""
    return Path.home() / ".bnm_converter" / "cache.json"


def save_snapshot(
    snapshot: RatesSnapshot,
    cache_path: Optional[Path] = None,
) -> Path:
    """Persist ``snapshot`` atomically as JSON with string-serialized decimals."""
    target_path = cache_path if cache_path is not None else get_default_cache_path()
    target_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "date": snapshot.date.isoformat(),
        "rates": {
            code: {
                "code": rate.code,
                "name": rate.name,
                "rate_per_unit": str(rate.rate_per_unit),
            }
            for code, rate in sorted(snapshot.rates.items())
        },
    }

    fd, tmp_name = tempfile.mkstemp(
        prefix=".cache-",
        suffix=".tmp",
        dir=str(target_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target_path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    return target_path


def inspect_cache(
    cache_path: Optional[Path] = None,
) -> tuple[Optional[RatesSnapshot], bool]:
    """Load the cached snapshot and report whether a corrupt/unreadable file exists.

    Returns ``(snapshot, is_invalid)``:
    - ``(RatesSnapshot, False)`` when a valid cache was loaded.
    - ``(None, False)`` when no cache file exists.
    - ``(None, True)`` when a cache file exists but cannot be read or fails validation.
    """
    target_path = cache_path if cache_path is not None else get_default_cache_path()
    if not target_path.exists():
        return None, False

    try:
        raw_text = target_path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, True

    snapshot = _parse_cache_payload(data)
    if snapshot is None:
        return None, True
    return snapshot, False


def load_snapshot(cache_path: Optional[Path] = None) -> Optional[RatesSnapshot]:
    """Load the cached snapshot, returning ``None`` if absent or invalid."""
    snapshot, _ = inspect_cache(cache_path)
    return snapshot


def _parse_cache_payload(data: object) -> Optional[RatesSnapshot]:
    """Validate and reconstruct a ``RatesSnapshot`` from decoded JSON data."""
    if not isinstance(data, dict):
        return None

    raw_date = data.get("date")
    raw_rates = data.get("rates")
    if not isinstance(raw_date, str) or not isinstance(raw_rates, dict) or not raw_rates:
        return None

    try:
        snapshot_date = date.fromisoformat(raw_date)
    except ValueError:
        return None

    rates: dict[str, CurrencyRate] = {}
    for key, entry in raw_rates.items():
        if not isinstance(key, str) or not isinstance(entry, dict):
            return None
        code = entry.get("code")
        name = entry.get("name")
        rate_str = entry.get("rate_per_unit")
        if (
            not isinstance(code, str)
            or not code.strip()
            or code != code.strip()
            or code != key
        ):
            return None
        if not isinstance(name, str) or not name.strip():
            return None
        if not isinstance(rate_str, str) or not rate_str.strip():
            return None
        try:
            rate_value = Decimal(rate_str)
        except InvalidOperation:
            return None
        if not rate_value.is_finite() or rate_value <= 0:
            return None

        try:
            rates[code] = CurrencyRate(code=code, name=name.strip(), rate_per_unit=rate_value)
        except ValueError:
            return None

    try:
        return RatesSnapshot(date=snapshot_date, rates=rates)
    except ValueError:
        return None


class RatesCache:
    """Object-oriented wrapper around persistent snapshot caching."""

    def __init__(self, cache_path: Optional[Path] = None) -> None:
        self.cache_path = cache_path

    def save(self, snapshot: RatesSnapshot) -> Path:
        """Save ``snapshot`` to the configured cache file."""
        return save_snapshot(snapshot, cache_path=self.cache_path)

    def load(self) -> Optional[RatesSnapshot]:
        """Load the cached snapshot, returning ``None`` when absent or invalid."""
        return load_snapshot(cache_path=self.cache_path)

    def inspect(self) -> tuple[Optional[RatesSnapshot], bool]:
        """Return ``(snapshot, is_invalid)`` for the configured cache file."""
        return inspect_cache(cache_path=self.cache_path)
