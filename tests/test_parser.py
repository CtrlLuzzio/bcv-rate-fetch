from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from bcv_rate_fetch import (
    BcvCurrencyError,
    BcvParseError,
    BcvSnapshot,
    parse_bcv_html,
    to_csv,
    to_dict,
    to_json,
)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "bcv_real_sample.html"
FIXED_NOW = datetime(2026, 12, 28, 17, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def sample_html() -> str:
    return FIXTURE_PATH.read_text(encoding="utf-8")


def test_parse_default_currencies(sample_html: str) -> None:
    snapshot = parse_bcv_html(sample_html, fetched_at=FIXED_NOW)

    assert snapshot.value_date == date(2026, 12, 28)
    assert snapshot.fetched_at == FIXED_NOW
    assert set(snapshot.rates.keys()) == {"USD", "EUR"}
    assert snapshot.rates["USD"] == Decimal("949.22260000")
    assert snapshot.rates["EUR"] == Decimal("1012.83000642")


def test_parse_all_currencies_case_insensitive_and_deduplicated(sample_html: str) -> None:
    snapshot = parse_bcv_html(
        sample_html,
        currencies=[" usd ", "EUR", "cny", "TRY", "rub", "USD"],
        fetched_at=FIXED_NOW,
    )

    assert list(snapshot.rates.keys()) == ["USD", "EUR", "CNY", "TRY", "RUB"]
    assert snapshot.rates["USD"] == Decimal("949.22260000")
    assert snapshot.rates["EUR"] == Decimal("1012.83000642")
    assert snapshot.rates["CNY"] == Decimal("141.61160674")
    assert snapshot.rates["TRY"] == Decimal("18.43604242")
    assert snapshot.rates["RUB"] == Decimal("11.45792463")


def test_parse_handles_thousands_separator() -> None:
    html = (
        '<div class="view-tipo-de-cambio-oficial-del-bcv">'
        '<div class="view-content">'
        '<div id="dolar"><strong> 1.234,56780000 </strong></div>'
        '<span class="date-display-single" property="dc:date" '
        'content="2026-12-28T00:00:00-04:00"></span>'
        "</div></div>"
    )
    snapshot = parse_bcv_html(html, currencies=["USD"], fetched_at=FIXED_NOW)

    assert snapshot.rates["USD"] == Decimal("1234.56780000")


def test_rejects_unsupported_or_empty_currencies(sample_html: str) -> None:
    with pytest.raises(BcvCurrencyError):
        parse_bcv_html(sample_html, currencies=["BTC"])

    with pytest.raises(BcvCurrencyError):
        parse_bcv_html(sample_html, currencies=[])


def test_raises_parse_error_when_container_missing() -> None:
    with pytest.raises(BcvParseError, match="container not found"):
        parse_bcv_html("<html><body><div id='dolar'><strong>100,00</strong></div></body></html>")


def test_raises_parse_error_when_date_missing(sample_html: str) -> None:
    broken_html = sample_html.replace('property="dc:date"', 'property="other"')
    with pytest.raises(BcvParseError, match="Value date"):
        parse_bcv_html(broken_html)


def test_serializers_output_exact_decimal_strings() -> None:
    snapshot = BcvSnapshot(
        value_date=date(2026, 12, 28),
        fetched_at=FIXED_NOW,
        rates={"USD": Decimal("949.22260000")},
    )

    payload = to_dict(snapshot, inverse_decimals=12)
    assert payload["value_date"] == "2026-12-28"
    assert payload["rates"]["USD"]["ves_per_unit"] == "949.22260000"
    assert payload["rates"]["USD"]["unit_per_ves"] == "0.001053493669"

    decoded = json.loads(to_json(snapshot, pretty=False))
    assert isinstance(decoded["rates"]["USD"]["ves_per_unit"], str)

    csv_lines = to_csv(snapshot).splitlines()
    assert len(csv_lines) == 2
    assert csv_lines[0].startswith("value_date,fetched_at,source,base_currency,currency,")
    assert ",USD,949.22260000,0.001053493669" in csv_lines[1]
    
@pytest.mark.parametrize(
    ("currency_code", "element_id"),
    [
        ("USD", "dolar"),
        ("EUR", "euro"),
        ("CNY", "yuan"),
        ("TRY", "lira"),
        ("RUB", "rublo"),
    ],
)
def test_missing_single_currency_fails_only_when_requested(
    sample_html: str,
    currency_code: str,
    element_id: str,
) -> None:
    broken_html = sample_html.replace(f'id="{element_id}"', 'id="removed"')

    with pytest.raises(BcvParseError, match=currency_code):
        parse_bcv_html(broken_html, currencies=[currency_code])

    other = "EUR" if currency_code == "USD" else "USD"
    snapshot = parse_bcv_html(broken_html, currencies=[other], fetched_at=FIXED_NOW)
    assert list(snapshot.rates.keys()) == [other]


def test_serializers_output_all_currencies_and_exact_rounding() -> None:
    snapshot = BcvSnapshot(
        value_date=date(2026, 12, 28),
        fetched_at=FIXED_NOW,
        rates={
            "USD": Decimal("1000.00"),  # exacta: 0.001000000000
            "EUR": Decimal("6.00"),     # redondea arriba: 0.166666666667
            "CNY": Decimal("3.00"),     # redondea abajo:  0.333333333333
            "TRY": Decimal("8.00"),     # exacta: 0.125000000000
            "RUB": Decimal("25.00"),    # exacta: 0.040000000000
        },
    )

    payload = to_dict(snapshot, inverse_decimals=12)
    assert list(payload["rates"].keys()) == ["USD", "EUR", "CNY", "TRY", "RUB"]
    assert payload["rates"]["USD"]["unit_per_ves"] == "0.001000000000"
    assert payload["rates"]["EUR"]["unit_per_ves"] == "0.166666666667"
    assert payload["rates"]["CNY"]["unit_per_ves"] == "0.333333333333"
    assert payload["rates"]["TRY"]["unit_per_ves"] == "0.125000000000"
    assert payload["rates"]["RUB"]["unit_per_ves"] == "0.040000000000"

    decoded = json.loads(to_json(snapshot, pretty=False))
    assert all(
        isinstance(pair["ves_per_unit"], str) and isinstance(pair["unit_per_ves"], str)
        for pair in decoded["rates"].values()
    )

    csv_lines = to_csv(snapshot).splitlines()
    assert len(csv_lines) == 6  # cabecera + 5 monedas
    assert [line.split(",")[4] for line in csv_lines[1:]] == ["USD", "EUR", "CNY", "TRY", "RUB"]