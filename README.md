# bcv-rate-fetch

Agnostic Python library and CLI to fetch official exchange rates directly from the **Banco Central de Venezuela (BCV)** website (`bcv.org.ve`), without third-party APIs or intermediaries.

> **Disclaimer:** This is an unofficial, independent tool and is not affiliated with, endorsed by, or operated by the Banco Central de Venezuela (BCV). For accounting, tax, or legal purposes, always verify the figures directly against [bcv.org.ve](https://www.bcv.org.ve/).

## Features

- **Direct primary source:** scrapes `bcv.org.ve` directly with configurable retries and timeouts.
- **Exact decimal precision:** uses `decimal.Decimal` internally and emits fixed-point strings in JSON/CSV to prevent floating-point drift across ERPs and languages.
- **Official value date (`Fecha Valor`):** parses the ISO `value_date` from the same rate container alongside UTC `fetched_at`.
- **All 5 BCV currencies:** `USD`, `EUR`, `CNY`, `TRY`, `RUB` in a single HTTP request.
- **Dual interface:** clean Python import (`fetch_bcv_snapshot`, `parse_bcv_html`) plus a machine-friendly CLI (`json`/`csv`, atomic file output, structured `stderr` errors, semantic exit codes).
- **Lightweight & typed:** Python 3.10+, only `requests` and `beautifulsoup4`, ships with `py.typed`.

## Installation

```bash
pip install bcv-rate-fetch
```

For isolated CLI usage on non-Python servers (PHP, Node, Go, Bash crons):

```bash
pipx install bcv-rate-fetch
```

## Python Library Usage

```python
from bcv_rate_fetch import fetch_bcv_snapshot, to_dict, to_json

snapshot = fetch_bcv_snapshot(currencies=("USD", "EUR"))

print(snapshot.value_date)    # datetime.date(2026, 12, 28)
print(snapshot.rates["USD"])  # Decimal('949.22260000')
print(snapshot.rates["EUR"])  # Decimal('1012.83000642')

# Language-agnostic payload (decimal strings + inverse rates)
payload = to_dict(snapshot)
json_str = to_json(snapshot, pretty=True)
```

For offline parsing or testing with saved HTML:

```python
from bcv_rate_fetch import parse_bcv_html

snapshot = parse_bcv_html(raw_html, currencies=("USD", "EUR", "CNY"))
```

## CLI Usage

```bash
# Default: USD and EUR as pretty JSON to stdout
bcv-rate-fetch

# Single-line JSON for pipes / subprocess consumers
bcv-rate-fetch --currencies USD,EUR,CNY --compact

# CSV output written atomically to disk
bcv-rate-fetch --format csv --currencies USD,EUR,CNY,TRY,RUB --output /var/cache/bcv/rates.csv

# Invoking via Python module (useful in crons without PATH)
python3 -m bcv_rate_fetch --format json --compact
```

### JSON Output Schema (`schema_version: "1.0"`)

```json
{
  "schema_version": "1.0",
  "source": "bcv",
  "base_currency": "VES",
  "value_date": "2026-12-28",
  "fetched_at": "2026-12-28T17:00:00+00:00",
  "rates": {
    "USD": {
      "ves_per_unit": "949.22260000",
      "unit_per_ves": "0.001053493669"
    }
  }
}
```

### Exit Codes

| Code | Meaning |
| :--- | :--- |
| `0` | Success (`stdout` contains valid JSON/CSV, or `--output` was written atomically). |
| `2` | Invalid arguments or unsupported currency code. |
| `3` | Network error after retries or HTML parsing failure (`bcv.org.ve` unreachable or DOM changed). |
| `4` | Filesystem I/O error writing `--output`. |

When `--format json` is active, errors are emitted to `stderr` as `{"error": {"type": "...", "message": "..."}}`, keeping `stdout` clean.

## TLS Note

The BCV portal frequently serves an incomplete TLS certificate chain, so `fetch_bcv_snapshot()` defaults to `verify=False` (with `InsecureRequestWarning` suppressed only around the BCV request). If you bundle the intermediate CA certificate in your environment, pass `verify="/path/to/bcv-chain.pem"`.

## License

MIT — see [LICENSE](LICENSE).