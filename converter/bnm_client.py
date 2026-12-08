"""HTTP client for retrieving official BNM exchange-rate XML feeds."""

from __future__ import annotations

from datetime import date
import http.client
import socket
import urllib.error
import urllib.request

from converter.models import NetworkError

BNM_URL_TEMPLATE = "https://www.bnm.md/en/official_exchange_rates?get_xml=1&date={date}"
DEFAULT_TIMEOUT_SECONDS = 10


def build_rates_url(target_date: date) -> str:
    """Build the official BNM XML endpoint URL for a candidate date."""
    formatted_date = target_date.strftime("%d.%m.%Y")
    return BNM_URL_TEMPLATE.format(date=formatted_date)


def fetch_rates_xml(
    target_date: date,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> bytes:
    """Download the raw BNM XML payload for ``target_date``.

    Converts any network, HTTP protocol, or timeout failure into ``NetworkError``.
    """
    url = build_rates_url(target_date)
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            status = getattr(response, "status", None)
            if status is not None and status >= 400:
                raise NetworkError(
                    f"Сервер bnm.md вернул HTTP-статус {status} для даты {target_date.strftime('%d.%m.%Y')}."
                )
            return response.read()
    except NetworkError:
        raise
    except (
        urllib.error.HTTPError,
        urllib.error.URLError,
        http.client.HTTPException,
        TimeoutError,
        socket.timeout,
        OSError,
    ) as exc:
        raise NetworkError(
            f"Не удалось загрузить курсы валют с bnm.md за {target_date.strftime('%d.%m.%Y')}: {exc}"
        ) from exc


class BnmClient:
    """Configurable client for downloading BNM official exchange-rate XML."""

    def __init__(self, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> None:
        self.timeout = timeout

    def fetch_xml(self, target_date: date) -> bytes:
        """Fetch raw XML bytes for ``target_date``."""
        return fetch_rates_xml(target_date, timeout=self.timeout)
