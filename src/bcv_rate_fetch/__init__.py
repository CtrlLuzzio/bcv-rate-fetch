from __future__ import annotations

from importlib.metadata import version

from bcv_rate_fetch.client import (
    BCV_URL,
    CURRENCY_SELECTORS,
    SCHEMA_VERSION,
    BcvCurrencyError,
    BcvError,
    BcvNetworkError,
    BcvParseError,
    BcvSnapshot,
    fetch_bcv_snapshot,
    parse_bcv_html,
)
from bcv_rate_fetch.serializers import (
    BcvPayload,
    RatePairPayload,
    format_decimal,
    inverse_rate,
    to_csv,
    to_dict,
    to_json,
)

__version__ = version("bcv-rate-fetch")

__all__ = [
    "BCV_URL",
    "CURRENCY_SELECTORS",
    "SCHEMA_VERSION",
    "BcvCurrencyError",
    "BcvError",
    "BcvNetworkError",
    "BcvParseError",
    "BcvPayload",
    "BcvSnapshot",
    "RatePairPayload",
    "__version__",
    "fetch_bcv_snapshot",
    "format_decimal",
    "inverse_rate",
    "parse_bcv_html",
    "to_csv",
    "to_dict",
    "to_json",
]
