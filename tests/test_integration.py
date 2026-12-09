"""Integration tests: the real modules working together.

Unlike unit tests, nothing inside the application is mocked here:
real BnmClient (urllib) -> real parser -> real RatesService -> real JSON cache file.
Only bnm.md itself is replaced by a local HTTP server, so the tests are fast,
repeatable and work without internet.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
from typing import Iterator
from urllib.parse import parse_qs, urlparse

import pytest

import converter.bnm_client as bnm_client
from converter.background import LatestOnlyLoader
from converter.bnm_client import BnmClient
from converter.cache import RatesCache
from converter.models import ConversionRequest, RateLoadStatus, RateSource
from converter.rates_service import RatesService

FRIDAY = date(2026, 12, 4)
SATURDAY = date(2026, 12, 5)
SUNDAY = date(2026, 12, 6)
MONDAY = date(2026, 12, 7)


def bnm_xml(day: date, usd: str = "18.5843", eur: str = "20.0000") -> bytes:
    """XML in the same format as https://www.bnm.md/en/official_exchange_rates?get_xml=1."""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<ValCurs Date="{day:%d.%m.%Y}" name="Official exchange rate">
  <Valute ID="44"><NumCode>840</NumCode><CharCode>USD</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>{usd}</Value></Valute>
  <Valute ID="47"><NumCode>978</NumCode><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>{eur}</Value></Valute>
  <Valute ID="36"><NumCode>643</NumCode><CharCode>RUB</CharCode><Nominal>10</Nominal><Name>Russian Ruble</Name><Value>2,3500</Value></Valute>
</ValCurs>""".encode("utf-8")


def empty_xml(day: date) -> bytes:
    """What BNM returns for weekends and holidays: ValCurs without Valute."""
    return f'<?xml version="1.0" encoding="UTF-8"?><ValCurs Date="{day:%d.%m.%Y}" name="Official exchange rate"></ValCurs>'.encode()


class FakeBnmServer:
    """Local HTTP server that answers like bnm.md. Responses are configured per date."""

    def __init__(self) -> None:
        self.responses: dict[str, tuple[int, bytes]] = {}
        self.requested: list[str] = []
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 (http.server API)
                query = parse_qs(urlparse(self.path).query)
                day = query.get("date", [""])[0]
                server.requested.append(day)
                status, body = server.responses.get(day, (200, empty_xml(date.today())))
                self.send_response(status)
                self.send_header("Content-Type", "text/xml; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args: object) -> None:
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def set(self, day: date, body: bytes, status: int = 200) -> None:
        self.responses[f"{day:%d.%m.%Y}"] = (status, body)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture
def bnm(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeBnmServer]:
    """Start the fake bnm.md and point the real BnmClient at it."""
    server = FakeBnmServer()
    server.start()
    monkeypatch.setattr(
        bnm_client,
        "BNM_URL_TEMPLATE",
        f"http://127.0.0.1:{server.port}/en/official_exchange_rates?get_xml=1&date={{date}}",
    )
    # never send local test traffic through a system proxy
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    yield server
    server.stop()


def make_service(cache_file: Path) -> RatesService:
    """Same wiring as app.build_service(), but with a temporary cache file."""
    return RatesService(client=BnmClient(timeout=2), cache=RatesCache(cache_file))


def request(amount: str, src: str, dst: str, day: date) -> ConversionRequest:
    return ConversionRequest(amount=Decimal(amount), from_code=src, to_code=dst, requested_date=day)


def test_full_chain_online_load_convert_and_cache_file(bnm: FakeBnmServer, tmp_path: Path) -> None:
    bnm.set(MONDAY, bnm_xml(MONDAY))
    cache_file = tmp_path / "cache.json"
    service = make_service(cache_file)

    outcome = service.load_rates(MONDAY)
    there = service.convert(request("100", "USD", "MDL", MONDAY), outcome)
    back = service.convert(request(str(there.amount), "MDL", "USD", MONDAY), outcome)

    assert outcome.status == RateLoadStatus.FRESH
    assert outcome.source == RateSource.BNM
    assert there.amount == Decimal("1858.43")
    assert back.amount == Decimal("100.00")
    # the real cache file was written and contains the rates
    saved = json.loads(cache_file.read_text(encoding="utf-8"))
    assert saved["date"] == "2026-12-07"
    assert set(saved["rates"]) == {"USD", "EUR", "RUB"}
    assert bnm.requested == ["07.12.2026"]


def test_weekend_falls_back_to_friday_over_http(bnm: FakeBnmServer, tmp_path: Path) -> None:
    bnm.set(SUNDAY, empty_xml(SUNDAY))
    bnm.set(SATURDAY, empty_xml(SATURDAY))
    bnm.set(FRIDAY, bnm_xml(FRIDAY, usd="18.4000"))

    outcome = make_service(tmp_path / "cache.json").load_rates(SUNDAY)

    assert outcome.status == RateLoadStatus.PREVIOUS_BUSINESS_DAY
    assert outcome.snapshot is not None and outcome.snapshot.date == FRIDAY
    assert "04.12.2026" in (outcome.message or "")
    assert bnm.requested == ["06.12.2026", "05.12.2026", "04.12.2026"]


def test_cache_survives_restart_and_is_offered_when_server_fails(bnm: FakeBnmServer, tmp_path: Path) -> None:
    cache_file = tmp_path / "cache.json"
    bnm.set(MONDAY, bnm_xml(MONDAY))
    make_service(cache_file).load_rates(MONDAY)  # 1st app run: online, cache saved

    tuesday = MONDAY + timedelta(days=1)
    bnm.set(tuesday, b"Internal Server Error", status=500)
    restarted = make_service(cache_file)  # 2nd app run: new objects, same file
    offer = restarted.load_rates(tuesday)
    accepted = restarted.accept_cache_offer(offer)
    result = restarted.convert(request("100", "USD", "MDL", tuesday), accepted)

    assert offer.status == RateLoadStatus.CACHE_OFFER
    assert accepted.source == RateSource.CACHE
    assert accepted.snapshot is not None and accepted.snapshot.date == MONDAY
    assert result.amount == Decimal("1858.43")


def test_server_unreachable_without_cache_does_not_crash(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # a port where nothing is listening = "no internet"
    server = FakeBnmServer()
    dead_port = server.port
    server.httpd.server_close()
    monkeypatch.setattr(
        bnm_client, "BNM_URL_TEMPLATE", f"http://127.0.0.1:{dead_port}/x?date={{date}}"
    )
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")

    outcome = make_service(tmp_path / "missing.json").load_rates(MONDAY)

    assert outcome.status == RateLoadStatus.NETWORK_ERROR
    assert outcome.snapshot is None
    assert "bnm.md" in (outcome.message or "")


def test_html_page_instead_of_xml_is_skipped_and_previous_day_used(bnm: FakeBnmServer, tmp_path: Path) -> None:
    bnm.set(MONDAY, b"<html><body>Site under maintenance</body></html>")
    bnm.set(SUNDAY, empty_xml(SUNDAY))
    bnm.set(SATURDAY, empty_xml(SATURDAY))
    bnm.set(FRIDAY, bnm_xml(FRIDAY))

    outcome = make_service(tmp_path / "cache.json").load_rates(MONDAY)

    assert outcome.status == RateLoadStatus.PREVIOUS_BUSINESS_DAY
    assert outcome.snapshot is not None and outcome.snapshot.date == FRIDAY


def test_background_loader_with_real_service_and_thread(bnm: FakeBnmServer, tmp_path: Path) -> None:
    # the same path the GUI uses: LatestOnlyLoader -> worker thread -> RatesService -> HTTP
    bnm.set(MONDAY, bnm_xml(MONDAY))
    loader = LatestOnlyLoader(make_service(tmp_path / "cache.json").load_rates)

    generation = loader.start(MONDAY)
    results = []
    for _ in range(300):
        results = loader.drain()
        if results:
            break
        time.sleep(0.01)

    assert len(results) == 1
    got_generation, got_date, outcome = results[0]
    assert (got_generation, got_date) == (generation, MONDAY)
    assert outcome.status == RateLoadStatus.FRESH
