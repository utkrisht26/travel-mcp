"""
Regenerate the bundled country dataset used by `get_country_info`.

The REST Countries v3.1 API was retired, so the server ships the data
offline instead. This script trims the upstream file down to the fields
the tool uses.

Usage:
    curl -sSL -o countriesV3.1.json \\
      https://gitlab.com/restcountries/restcountries/-/raw/master/src/main/resources/countriesV3.1.json
    python scripts/update_country_data.py countriesV3.1.json

Data: REST Countries (https://gitlab.com/restcountries/restcountries), built
on mledoze/countries (https://github.com/mledoze/countries), ODbL 1.0.
"""

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "src" / "travel_mcp" / "data" / "countries.json"


def _str_list(value) -> list[str]:
    return [v for v in (value or []) if isinstance(v, str)]


def trim(country: dict) -> dict:
    name = country.get("name") or {}
    native = name.get("nativeName") or {}
    native_names = sorted(
        {n for v in native.values() for n in (v.get("common"), v.get("official")) if isinstance(n, str)}
    )
    return {
        "common": name.get("common", ""),
        "official": name.get("official", ""),
        "native": native_names,
        "alt": _str_list(country.get("altSpellings")),
        "cca2": country.get("cca2", ""),
        "cca3": country.get("cca3", ""),
        "capital": _str_list(country.get("capital")),
        "currencies": {
            code: {"name": str(info.get("name", "")), "symbol": str(info.get("symbol", ""))}
            for code, info in (country.get("currencies") or {}).items()
        },
        "languages": [v for v in (country.get("languages") or {}).values() if isinstance(v, str)],
        "timezones": _str_list(country.get("timezones")),
        "population": int(country.get("population") or 0),
        "region": country.get("region", ""),
        "subregion": country.get("subregion", ""),
    }


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if not isinstance(src, list) or len(src) < 200:
        sys.exit("Unexpected input: expected a JSON list of ~250 countries.")
    countries = sorted((trim(c) for c in src if c.get("cca2")), key=lambda c: c["common"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(countries, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
    )
    print(f"Wrote {len(countries)} countries to {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
