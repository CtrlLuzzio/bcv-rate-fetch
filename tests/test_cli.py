from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

import bcv_rate_fetch.cli as cli_module
from bcv_rate_fetch import (
    BcvCurrencyError,
    BcvNetworkError,
    BcvParseError,
    BcvSnapshot,
)
from bcv_rate_fetch.cli import (
    EXIT_FETCH_OR_PARSE,
    EXIT_INVALID_ARGS,
    EXIT_IO_ERROR,
    EXIT_OK,
    main,
)

FIXED_SNAPSHOT = BcvSnapshot(
    value_date=date(2026, 12, 28),
    fetched_at=datetime(2026, 12, 28, 17, 0, 0, tzinfo=timezone.utc),
    rates={
        "USD": Decimal("916.64770000"),
        "EUR": Decimal("1007.38670000"),
    },
)


def _mock_fetch_ok(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
    calls: list[dict[str, object]] = []

    def fake_fetch(
        currencies: Sequence[str] = ("USD", "EUR"),
        *,
        timeout: float = 15.0,
        retries: int = 2,
    ) -> BcvSnapshot:
        calls.append(
            {
                "currencies": list(currencies),
                "timeout": timeout,
                "retries": retries,
            }
        )
        return FIXED_SNAPSHOT

    monkeypatch.setattr(cli_module, "fetch_bcv_snapshot", fake_fetch)
    return calls


def test_cli_json_stdout_and_argument_forwarding(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls = _mock_fetch_ok(monkeypatch)

    exit_code = main(["--currencies", "USD,EUR", "--timeout", "7.5", "--retries", "1"])
    captured = capsys.readouterr()

    assert exit_code == EXIT_OK
    assert captured.err == ""
    assert calls == [{"currencies": ["USD", "EUR"], "timeout": 7.5, "retries": 1}]

    payload = json.loads(captured.out)
    assert payload["value_date"] == "2026-12-28"
    assert payload["rates"]["USD"]["ves_per_unit"] == "916.64770000"
    assert payload["rates"]["EUR"]["ves_per_unit"] == "1007.38670000"


def test_cli_json_compact_emits_single_line(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _mock_fetch_ok(monkeypatch)

    exit_code = main(["--format", "json", "--compact"])
    captured = capsys.readouterr()

    assert exit_code == EXIT_OK
    assert captured.err == ""
    assert len(captured.out.strip().splitlines()) == 1
    assert json.loads(captured.out)["source"] == "bcv"


def test_cli_csv_stdout(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _mock_fetch_ok(monkeypatch)

    exit_code = main(["--format", "csv", "--inverse-decimals", "6"])
    captured = capsys.readouterr()

    assert exit_code == EXIT_OK
    assert captured.err == ""

    lines = captured.out.strip().splitlines()
    assert len(lines) == 3
    assert lines[0] == (
        "value_date,fetched_at,source,base_currency,currency,ves_per_unit,unit_per_ves"
    )
    assert "USD,916.64770000,0.001091" in lines[1]
    assert "EUR,1007.38670000,0.000993" in lines[2]


def test_cli_output_writes_atomically_without_tmp_leftover(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    _mock_fetch_ok(monkeypatch)
    out_file = tmp_path / "rates.json"

    exit_code = main(["--output", str(out_file), "--compact"])
    captured = capsys.readouterr()

    assert exit_code == EXIT_OK
    assert captured.out == ""
    assert captured.err == ""
    assert out_file.exists()
    assert not (tmp_path / ".rates.json.tmp").exists()
    assert json.loads(out_file.read_text(encoding="utf-8"))["value_date"] == "2026-12-28"


def test_cli_invalid_currency_returns_exit_2_with_json_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def fake_fetch(*args: object, **kwargs: object) -> BcvSnapshot:
        raise BcvCurrencyError("Unsupported currencies: BTC")

    monkeypatch.setattr(cli_module, "fetch_bcv_snapshot", fake_fetch)

    exit_code = main(["--currencies", "BTC"])
    captured = capsys.readouterr()

    assert exit_code == EXIT_INVALID_ARGS
    assert captured.out == ""

    err_payload = json.loads(captured.err)
    assert err_payload["error"]["type"] == "BcvCurrencyError"
    assert "BTC" in err_payload["error"]["message"]


def test_cli_invalid_inverse_decimals_returns_exit_2(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _mock_fetch_ok(monkeypatch)

    exit_code = main(["--inverse-decimals", "0"])
    captured = capsys.readouterr()

    assert exit_code == EXIT_INVALID_ARGS
    assert captured.out == ""
    assert json.loads(captured.err)["error"]["type"] == "ValueError"


@pytest.mark.parametrize(
    ("exc", "expected_type"),
    [
        (BcvNetworkError("Connection timed out"), "BcvNetworkError"),
        (BcvParseError("BCV rate box container not found"), "BcvParseError"),
    ],
)
@pytest.mark.parametrize("output_format", ["json", "csv"])
def test_cli_fetch_and_parse_errors_return_exit_3(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    exc: Exception,
    expected_type: str,
    output_format: str,
) -> None:
    def fake_fetch(*args: object, **kwargs: object) -> BcvSnapshot:
        raise exc

    monkeypatch.setattr(cli_module, "fetch_bcv_snapshot", fake_fetch)

    exit_code = main(["--format", output_format])
    captured = capsys.readouterr()

    assert exit_code == EXIT_FETCH_OR_PARSE
    assert captured.out == ""

    if output_format == "json":
        err_payload = json.loads(captured.err)
        assert err_payload["error"]["type"] == expected_type
    else:
        assert f"error ({expected_type}):" in captured.err


def test_cli_io_error_returns_exit_4(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    _mock_fetch_ok(monkeypatch)
    missing_dir_target = tmp_path / "does-not-exist" / "rates.json"

    exit_code = main(["--output", str(missing_dir_target)])
    captured = capsys.readouterr()

    assert exit_code == EXIT_IO_ERROR
    assert captured.out == ""
    assert json.loads(captured.err)["error"]["type"] == "FileNotFoundError"