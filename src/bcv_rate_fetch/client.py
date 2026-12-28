from __future__ import annotations

import time
import warnings
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation

import requests
from bs4 import BeautifulSoup
from bs4.element import Tag
from urllib3.exceptions import InsecureRequestWarning

BCV_URL = "https://www.bcv.org.ve/"
SCHEMA_VERSION = "1.0"
CONTAINER_SELECTOR = ".view-tipo-de-cambio-oficial-del-bcv .view-content"
DATE_SELECTOR = "span.date-display-single[property='dc:date']"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

CURRENCY_SELECTORS: dict[str, str] = {
    "USD": "dolar",
    "EUR": "euro",
    "CNY": "yuan",
    "TRY": "lira",
    "RUB": "rublo",
}


class BcvError(Exception):
    """Base exception for bcv-rate-fetch."""


class BcvCurrencyError(BcvError, ValueError):
    """Raised when an empty or unsupported currency code is requested."""


class BcvParseError(BcvError, ValueError):
    """Raised when the BCV HTML structure or values cannot be parsed."""


class BcvNetworkError(BcvError):
    """Raised when fetching the BCV page fails after retries."""


@dataclass(frozen=True)
class BcvSnapshot:
    value_date: date
    fetched_at: datetime
    rates: dict[str, Decimal]
    base_currency: str = "VES"
    source: str = "bcv"
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if not self.rates:
            raise BcvParseError("Snapshot must contain at least one currency rate.")
        for code, value in self.rates.items():
            if not value.is_finite() or value <= 0:
                raise BcvParseError(f"Invalid rate for {code}: {value!r}")


def _normalize_currencies(currencies: Sequence[str]) -> tuple[str, ...]:
    cleaned = tuple(dict.fromkeys(code.strip().upper() for code in currencies if code.strip()))
    if not cleaned:
        raise BcvCurrencyError("At least one currency code must be provided.")

    unknown = [code for code in cleaned if code not in CURRENCY_SELECTORS]
    if unknown:
        supported = ", ".join(CURRENCY_SELECTORS)
        raise BcvCurrencyError(
            f"Unsupported currencies: {', '.join(unknown)}. Valid: {supported}"
        )
    return cleaned


def _parse_rate(container: Tag, currency_code: str, element_id: str) -> Decimal:
    tag = container.select_one(f"#{element_id} strong")
    if tag is None:
        raise BcvParseError(
            f"Selector '#{element_id} strong' ({currency_code}) not found in BCV rate box."
        )

    clean_text = tag.get_text(strip=True).replace(".", "").replace(",", ".")
    try:
        return Decimal(clean_text)
    except InvalidOperation as exc:
        raise BcvParseError(
            f"Invalid numeric value for {currency_code}: {clean_text!r}"
        ) from exc


def _parse_value_date(container: Tag) -> date:
    date_tag = container.select_one(DATE_SELECTOR)
    if date_tag is None:
        raise BcvParseError("Value date span not found in BCV rate box.")

    raw_content = date_tag.get("content")
    if not isinstance(raw_content, str) or not raw_content.strip():
        raise BcvParseError("Missing or empty 'content' attribute on BCV value date tag.")

    try:
        return datetime.fromisoformat(raw_content.strip()).date()
    except ValueError as exc:
        raise BcvParseError(f"Invalid ISO date in BCV value date: {raw_content!r}") from exc


def parse_bcv_html(
    html: str,
    currencies: Sequence[str] = ("USD", "EUR"),
    *,
    fetched_at: datetime | None = None,
) -> BcvSnapshot:
    """Parses raw BCV homepage HTML into an immutable snapshot without network I/O."""
    normalized = _normalize_currencies(currencies)
    soup = BeautifulSoup(html, "html.parser")

    rate_box = soup.select_one(CONTAINER_SELECTOR)
    if rate_box is None:
        raise BcvParseError("BCV rate box container not found in HTML.")

    rates = {
        code: _parse_rate(rate_box, code, CURRENCY_SELECTORS[code])
        for code in normalized
    }
    value_date = _parse_value_date(rate_box)
    timestamp = (
        fetched_at if fetched_at is not None else datetime.now(timezone.utc).replace(microsecond=0)
    )

    return BcvSnapshot(value_date=value_date, fetched_at=timestamp, rates=rates)


def fetch_bcv_snapshot(
    currencies: Sequence[str] = ("USD", "EUR"),
    *,
    timeout: float = 15.0,
    retries: int = 2,
    retry_delay: float = 1.0,
    verify: bool | str = False,
    url: str = BCV_URL,
) -> BcvSnapshot:
    """Downloads the BCV page with retries and returns an immutable BcvSnapshot."""
    normalized = _normalize_currencies(currencies)
    if timeout <= 0:
        raise ValueError("timeout must be greater than 0.")
    if retries < 0:
        raise ValueError("retries must be >= 0.")

    headers = {"User-Agent": DEFAULT_USER_AGENT}
    last_error: requests.RequestException | None = None

    for attempt in range(retries + 1):
        try:
            with warnings.catch_warnings():
                if verify is False:
                    warnings.simplefilter("ignore", InsecureRequestWarning)
                response = requests.get(url, headers=headers, timeout=timeout, verify=verify)

            if 400 <= response.status_code < 500:
                raise BcvNetworkError(f"BCV returned client error HTTP {response.status_code}.")

            response.raise_for_status()
            return parse_bcv_html(response.text, currencies=normalized)
        except requests.RequestException as exc:
            last_error = exc
            if attempt < retries and retry_delay > 0:
                time.sleep(retry_delay * (attempt + 1))

    raise BcvNetworkError(
        f"Failed to fetch BCV page after {retries + 1} attempt(s): {last_error}"
    ) from last_error