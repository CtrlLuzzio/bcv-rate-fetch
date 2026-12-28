from __future__ import annotations

import csv
import io
import json
from decimal import ROUND_HALF_UP, Decimal
from typing import TypedDict

from bcv_rate_fetch.client import BcvSnapshot


class RatePairPayload(TypedDict):
    ves_per_unit: str
    unit_per_ves: str


class BcvPayload(TypedDict):
    schema_version: str
    source: str
    base_currency: str
    value_date: str
    fetched_at: str
    rates: dict[str, RatePairPayload]


def inverse_rate(rate: Decimal, decimals: int = 12) -> Decimal:
    """Computes 1 / rate rounded to the requested number of decimal places."""
    if decimals < 1:
        raise ValueError("decimals must be >= 1.")
    quantum = Decimal(1).scaleb(-decimals)
    return (Decimal(1) / rate).quantize(quantum, rounding=ROUND_HALF_UP)


def format_decimal(value: Decimal) -> str:
    """Formats a Decimal in fixed-point notation without scientific exponents."""
    return format(value, "f")


def to_dict(snapshot: BcvSnapshot, *, inverse_decimals: int = 12) -> BcvPayload:
    """Serializes a snapshot into a language-agnostic dict with decimal strings."""
    return {
        "schema_version": snapshot.schema_version,
        "source": snapshot.source,
        "base_currency": snapshot.base_currency,
        "value_date": snapshot.value_date.isoformat(),
        "fetched_at": snapshot.fetched_at.isoformat(),
        "rates": {
            code: {
                "ves_per_unit": format_decimal(rate),
                "unit_per_ves": format_decimal(inverse_rate(rate, inverse_decimals)),
            }
            for code, rate in snapshot.rates.items()
        },
    }


def to_json(snapshot: BcvSnapshot, *, pretty: bool = True, inverse_decimals: int = 12) -> str:
    """Serializes a snapshot to JSON."""
    payload = to_dict(snapshot, inverse_decimals=inverse_decimals)
    return json.dumps(payload, ensure_ascii=False, indent=2 if pretty else None)


def to_csv(snapshot: BcvSnapshot, *, inverse_decimals: int = 12) -> str:
    """Serializes a snapshot to CSV (one row per currency)."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "value_date",
            "fetched_at",
            "source",
            "base_currency",
            "currency",
            "ves_per_unit",
            "unit_per_ves",
        ]
    )
    for code, rate in snapshot.rates.items():
        writer.writerow(
            [
                snapshot.value_date.isoformat(),
                snapshot.fetched_at.isoformat(),
                snapshot.source,
                snapshot.base_currency,
                code,
                format_decimal(rate),
                format_decimal(inverse_rate(rate, inverse_decimals)),
            ]
        )
    return buf.getvalue().rstrip("\n")