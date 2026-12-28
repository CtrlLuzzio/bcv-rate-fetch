from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
import requests

import bcv_rate_fetch.client as client_module
from bcv_rate_fetch import BcvNetworkError, BcvParseError, fetch_bcv_snapshot

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "bcv_real_sample.html"


class FakeResponse:
    def __init__(self, status_code: int, text: str = "") -> None:
        self.status_code = status_code
        self.text = text

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


def test_fetch_retries_on_timeout_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    sample_html = FIXTURE_PATH.read_text(encoding="utf-8")
    attempts = 0
    sleeps: list[float] = []

    def fake_get(*args: object, **kwargs: object) -> FakeResponse:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise requests.Timeout("read timed out")
        return FakeResponse(200, sample_html)

    monkeypatch.setattr(client_module.requests, "get", fake_get)
    monkeypatch.setattr(client_module.time, "sleep", sleeps.append)

    snapshot = fetch_bcv_snapshot(currencies=["USD"], retries=2, retry_delay=0.5)

    assert attempts == 3
    assert sleeps == [0.5, 1.0]
    assert snapshot.rates["USD"] == Decimal("949.22260000")


def test_fetch_retries_on_5xx_until_exhausted(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts = 0
    sleeps: list[float] = []

    def fake_get(*args: object, **kwargs: object) -> FakeResponse:
        nonlocal attempts
        attempts += 1
        return FakeResponse(503, "Service Unavailable")

    monkeypatch.setattr(client_module.requests, "get", fake_get)
    monkeypatch.setattr(client_module.time, "sleep", sleeps.append)

    with pytest.raises(BcvNetworkError, match="after 3 attempt"):
        fetch_bcv_snapshot(currencies=["USD"], retries=2, retry_delay=0.5)

    assert attempts == 3
    assert sleeps == [0.5, 1.0]


def test_fetch_does_not_retry_on_4xx(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts = 0
    sleeps: list[float] = []

    def fake_get(*args: object, **kwargs: object) -> FakeResponse:
        nonlocal attempts
        attempts += 1
        return FakeResponse(404, "Not Found")

    monkeypatch.setattr(client_module.requests, "get", fake_get)
    monkeypatch.setattr(client_module.time, "sleep", sleeps.append)

    with pytest.raises(BcvNetworkError, match="HTTP 404"):
        fetch_bcv_snapshot(currencies=["USD"], retries=2, retry_delay=0.5)

    assert attempts == 1
    assert sleeps == []


def test_fetch_does_not_retry_on_parse_error(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts = 0

    def fake_get(*args: object, **kwargs: object) -> FakeResponse:
        nonlocal attempts
        attempts += 1
        return FakeResponse(200, "<html><body>broken</body></html>")

    monkeypatch.setattr(client_module.requests, "get", fake_get)

    with pytest.raises(BcvParseError):
        fetch_bcv_snapshot(currencies=["USD"], retries=2, retry_delay=0.0)

    assert attempts == 1


def test_fetch_validates_timeout_and_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_if_called(*args: object, **kwargs: object) -> FakeResponse:
        raise AssertionError("requests.get should not be called")

    monkeypatch.setattr(client_module.requests, "get", fail_if_called)

    with pytest.raises(ValueError, match="timeout"):
        fetch_bcv_snapshot(timeout=0)

    with pytest.raises(ValueError, match="retries"):
        fetch_bcv_snapshot(retries=-1)