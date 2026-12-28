from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from bcv_rate_fetch import CURRENCY_SELECTORS, fetch_bcv_snapshot


@pytest.mark.live
def test_fetch_live_bcv_all_currencies() -> None:
    snapshot = fetch_bcv_snapshot(currencies=tuple(CURRENCY_SELECTORS.keys()))

    assert isinstance(snapshot.value_date, date)
    assert snapshot.value_date >= date(2026, 1, 1)
    assert snapshot.value_date <= date.today() + timedelta(days=7)

    for code in CURRENCY_SELECTORS:
        rate = snapshot.rates[code]
        assert isinstance(rate, Decimal)
        assert rate > 0