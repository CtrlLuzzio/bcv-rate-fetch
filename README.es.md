# bcv-rate-fetch

Librería Python y CLI agnóstica para obtener las tasas de cambio oficiales directamente desde el portal del **Banco Central de Venezuela (BCV)** (`bcv.org.ve`), sin APIs de terceros ni intermediarios.

> **Aviso legal:** Esta es una herramienta independiente y no oficial; no está afiliada, respaldada ni operada por el Banco Central de Venezuela (BCV). Para fines contables, fiscales o legales, verifique siempre las cifras directamente en [bcv.org.ve](https://www.bcv.org.ve/).

## Características

- **Fuente primaria directa:** consulta `bcv.org.ve` directamente con reintentos y *timeouts* configurables.
- **Precisión decimal exacta:** usa `decimal.Decimal` internamente y emite cadenas en punto fijo en JSON/CSV para evitar pérdida de precisión por `float` entre ERPs y otros lenguajes.
- **Fecha Valor oficial:** extrae la `value_date` en formato ISO desde el mismo contenedor de tasas junto con `fetched_at` en UTC.
- **Las 5 monedas del BCV:** `USD`, `EUR`, `CNY`, `TRY` y `RUB` en una sola petición HTTP.
- **Interfaz dual:** importación limpia en Python (`fetch_bcv_snapshot`, `parse_bcv_html`) más una CLI orientada a máquinas (`json`/`csv`, escritura atómica a archivo, errores estructurados en `stderr` y códigos de salida semánticos).
- **Ligera y tipada:** Python 3.10+, solo `requests` y `beautifulsoup4`, incluye `py.typed`.

## Instalación

```bash
pip install bcv-rate-fetch
```

Para uso aislado como CLI en servidores donde el sistema principal no es Python (PHP, Node, Go, crons de Bash):

```bash
pipx install bcv-rate-fetch
```

## Uso como librería Python

```python
from bcv_rate_fetch import fetch_bcv_snapshot, to_dict, to_json

snapshot = fetch_bcv_snapshot(currencies=("USD", "EUR"))

print(snapshot.value_date)    # datetime.date(2026, 12, 28)
print(snapshot.rates["USD"])  # Decimal('949.22260000')
print(snapshot.rates["EUR"])  # Decimal('1012.83000642')

# Payload agnóstico al lenguaje (strings decimales + tasas inversas)
payload = to_dict(snapshot)
json_str = to_json(snapshot, pretty=True)
```

Para parseo offline o pruebas con HTML guardado:

```python
from bcv_rate_fetch import parse_bcv_html

snapshot = parse_bcv_html(raw_html, currencies=("USD", "EUR", "CNY"))
```

## Uso desde la CLI

```bash
# Por defecto: USD y EUR en JSON formateado hacia stdout
bcv-rate-fetch

# JSON en una sola línea para pipes o subprocesos
bcv-rate-fetch --currencies USD,EUR,CNY --compact

# Salida CSV escrita de forma atómica en disco
bcv-rate-fetch --format csv --currencies USD,EUR,CNY,TRY,RUB --output /var/cache/bcv/rates.csv

# Ejecución como módulo Python (útil en crons sin PATH configurado)
python3 -m bcv_rate_fetch --format json --compact
```

### Esquema de salida JSON (`schema_version: "1.0"`)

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

### Códigos de salida

| Código | Significado |
| :--- | :--- |
| `0` | Éxito (`stdout` contiene JSON/CSV válido, o `--output` se escribió de forma atómica). |
| `2` | Argumentos inválidos o código de moneda no soportado. |
| `3` | Error de red tras agotar reintentos o fallo al parsear el HTML (`bcv.org.ve` inaccesible o cambio en el DOM). |
| `4` | Error de E/S en el sistema de archivos al escribir `--output`. |

Cuando `--format json` está activo, los errores se emiten por `stderr` como `{"error": {"type": "...", "message": "..."}}`, manteniendo `stdout` limpio.

## Nota sobre TLS

El portal del BCV suele servir una cadena de certificados TLS incompleta, por lo que `fetch_bcv_snapshot()` usa `verify=False` por defecto (suprimiendo `InsecureRequestWarning` únicamente alrededor de la petición al BCV). Si dispones del certificado intermedio de la CA en tu entorno, puedes pasar `verify="/ruta/a/bcv-chain.pem"`.

## Licencia

MIT — ver [LICENSE](LICENSE).