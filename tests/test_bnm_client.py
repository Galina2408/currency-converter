"""Unit tests for converter.bnm_client with mocked network transport."""

from __future__ import annotations

from datetime import date
import http.client
import socket
import urllib.error
import urllib.request

import pytest

from converter.bnm_client import (
    BnmClient,
    DEFAULT_TIMEOUT_SECONDS,
    build_rates_url,
    fetch_rates_xml,
)
from converter.models import NetworkError


class _FakeResponse:
    def __init__(self, payload: bytes, status: int = 200) -> None:
        self._payload = payload
        self.status = status

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


def test_build_rates_url_formats_dd_mm_yyyy() -> None:
    url = build_rates_url(date(2026, 3, 5))
    assert url == "https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=05.03.2026"


def test_fetch_rates_xml_uses_expected_url_and_10_second_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}
    expected_bytes = b"<ValCurs Date='09.12.2026'></ValCurs>"

    def fake_urlopen(url: str, timeout: float):
        captured["url"] = url
        captured["timeout"] = timeout
        return _FakeResponse(expected_bytes, status=200)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    result = fetch_rates_xml(date(2026, 12, 9))

    assert result == expected_bytes
    assert captured["url"] == "https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=09.12.2026"
    assert captured["timeout"] == DEFAULT_TIMEOUT_SECONDS == 10


def test_bnm_client_passes_default_and_custom_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    timeouts: list[float] = []

    def fake_urlopen(url: str, timeout: float):
        timeouts.append(timeout)
        return _FakeResponse(b"<ValCurs Date='09.12.2026'/>", status=200)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    default_client = BnmClient()
    custom_client = BnmClient(timeout=4.5)

    default_client.fetch_xml(date(2026, 12, 9))
    custom_client.fetch_xml(date(2026, 12, 9))

    assert timeouts == [10, 4.5]


@pytest.mark.parametrize(
    "exc_factory",
    [
        pytest.param(lambda: urllib.error.URLError("connection refused"), id="url_error"),
        pytest.param(
            lambda: urllib.error.HTTPError(
                url="https://www.bnm.md/en/official_exchange_rates?get_xml=1&date=09.12.2026",
                code=503,
                msg="Service Unavailable",
                hdrs=None,
                fp=None,
            ),
            id="http_error",
        ),
        pytest.param(lambda: http.client.RemoteDisconnected("remote closed"), id="http_exception"),
        pytest.param(lambda: TimeoutError("timed out"), id="timeout_error"),
        pytest.param(lambda: socket.timeout("socket timeout"), id="socket_timeout"),
        pytest.param(lambda: OSError("network unreachable"), id="os_error"),
    ],
)
def test_fetch_rates_xml_converts_transport_failures_to_network_error(
    monkeypatch: pytest.MonkeyPatch,
    exc_factory,
) -> None:
    def failing_urlopen(url: str, timeout: float):
        raise exc_factory()

    monkeypatch.setattr(urllib.request, "urlopen", failing_urlopen)

    with pytest.raises(NetworkError):
        fetch_rates_xml(date(2026, 12, 9))


@pytest.mark.parametrize("status_code", [400, 404, 500, 502])
def test_fetch_rates_xml_raises_network_error_for_http_error_status(
    monkeypatch: pytest.MonkeyPatch,
    status_code: int,
) -> None:
    def fake_urlopen(url: str, timeout: float):
        return _FakeResponse(b"error", status=status_code)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    with pytest.raises(NetworkError):
        fetch_rates_xml(date(2026, 12, 9))
