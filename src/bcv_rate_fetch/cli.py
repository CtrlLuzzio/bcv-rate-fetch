from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from bcv_rate_fetch.client import (
    BcvCurrencyError,
    BcvNetworkError,
    BcvParseError,
    fetch_bcv_snapshot,
)
from bcv_rate_fetch.serializers import to_csv, to_json

EXIT_OK = 0
EXIT_INVALID_ARGS = 2
EXIT_FETCH_OR_PARSE = 3
EXIT_IO_ERROR = 4


def _write_atomic(path: Path, content: str) -> None:
    tmp_path = path.with_name(f".{path.name}.tmp")
    tmp_path.write_text(content, encoding="utf-8")
    tmp_path.replace(path)


def _emit_error(exc: Exception, *, output_format: str) -> None:
    if output_format == "json":
        payload = {
            "error": {
                "type": type(exc).__name__,
                "message": str(exc),
            }
        }
        sys.stderr.write(json.dumps(payload, ensure_ascii=False) + "\n")
    else:
        sys.stderr.write(f"error ({type(exc).__name__}): {exc}\n")


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bcv-rate-fetch",
        description="Fetch official BCV exchange rates directly from bcv.org.ve.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "csv"),
        default="json",
        help="Output format (default: json).",
    )
    parser.add_argument(
        "--currencies",
        default="USD,EUR",
        help="Comma-separated ISO codes: USD,EUR,CNY,TRY,RUB (default: USD,EUR).",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Emit single-line JSON (ignored for CSV).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Write atomically to a file instead of stdout.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        help="HTTP timeout per attempt in seconds (default: 15).",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=2,
        help="Retry attempts on transient network errors (default: 2).",
    )
    parser.add_argument(
        "--inverse-decimals",
        type=int,
        default=12,
        help="Decimal places for unit_per_ves (default: 12).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    currencies = [item for item in args.currencies.split(",") if item.strip()]

    try:
        snapshot = fetch_bcv_snapshot(
            currencies=currencies,
            timeout=args.timeout,
            retries=args.retries,
        )
        if args.format == "csv":
            output = to_csv(snapshot, inverse_decimals=args.inverse_decimals)
        else:
            output = to_json(
                snapshot,
                pretty=not args.compact,
                inverse_decimals=args.inverse_decimals,
            )

        if args.output is not None:
            _write_atomic(args.output, output + "\n")
        else:
            sys.stdout.write(output + "\n")
    except (BcvNetworkError, BcvParseError) as exc:
        _emit_error(exc, output_format=args.format)
        return EXIT_FETCH_OR_PARSE
    except (BcvCurrencyError, ValueError) as exc:
        _emit_error(exc, output_format=args.format)
        return EXIT_INVALID_ARGS
    except OSError as exc:
        _emit_error(exc, output_format=args.format)
        return EXIT_IO_ERROR

    return EXIT_OK