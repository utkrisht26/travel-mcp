"""
Input validation for tool arguments.

Every value that reaches an upstream URL path, or that controls how much
upstream work a single tool call triggers, is checked here first. Tool
arguments come from an LLM and must be treated as untrusted input.
"""

import math
import re

# ── Limits ──────────────────────────────────────────────────────────

MAX_RADIUS_M = 50_000
MAX_LIMIT = 100
MAX_DETAIL_FETCH = 20
MAX_KINDS_PER_DISCOVERY = 15
MAX_LIMIT_PER_CATEGORY = 20
MAX_FORECAST_DAYS = 16
MAX_AMOUNT = 1e12
MAX_NAME_LEN = 200

VALID_RATES = {"1", "2", "3", "1h", "2h", "3h"}

_XID_RE = re.compile(r"^[A-Za-z0-9]{1,64}$")
_COUNTRY_CODE_RE = re.compile(r"^[A-Za-z]{2}$")
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_KIND_RE = re.compile(r"^[a-z0-9_]{1,64}$")


class InputError(ValueError):
    """Raised when a tool argument is invalid. The message is safe to show the caller."""


def lat_lon(lat: float, lon: float, label: str = "") -> None:
    prefix = f"{label} " if label else ""
    if not (isinstance(lat, (int, float)) and math.isfinite(lat) and -90 <= lat <= 90):
        raise InputError(f"{prefix}latitude must be between -90 and 90.")
    if not (isinstance(lon, (int, float)) and math.isfinite(lon) and -180 <= lon <= 180):
        raise InputError(f"{prefix}longitude must be between -180 and 180.")


def radius(value: int | None) -> None:
    if value is not None and not (1 <= value <= MAX_RADIUS_M):
        raise InputError(f"radius must be between 1 and {MAX_RADIUS_M} meters.")


def limit(value: int, maximum: int = MAX_LIMIT, name: str = "limit") -> None:
    if not (1 <= value <= maximum):
        raise InputError(f"{name} must be between 1 and {maximum}.")


# OpenTripMap only serves these languages; anything else is a 400.
SUPPORTED_LANGS = ("en", "ru")


def lang(value: str) -> str:
    if value not in SUPPORTED_LANGS:
        raise InputError(f"lang must be one of: {', '.join(SUPPORTED_LANGS)} (OpenTripMap supports only these).")
    return value


def rate(value: str | None) -> None:
    if value is not None and value not in VALID_RATES:
        raise InputError(f"rate must be one of: {', '.join(sorted(VALID_RATES))}.")


def xid(value: str) -> str:
    if not _XID_RE.fullmatch(value or ""):
        raise InputError(f"Invalid xid {value[:64]!r}: expected an alphanumeric OpenTripMap ID like 'R123456'.")
    return value


def kinds(value: str | None) -> None:
    if value is None:
        return
    for item in value.split(","):
        item = item.strip()
        if item and not _KIND_RE.fullmatch(item):
            raise InputError(f"Invalid category {item[:64]!r}: use names from list_available_categories.")


def text(value: str, name: str, max_len: int = MAX_NAME_LEN) -> str:
    value = (value or "").strip()
    if not value:
        raise InputError(f"{name} must not be empty.")
    if len(value) > max_len:
        raise InputError(f"{name} must be at most {max_len} characters.")
    if re.search(r"[\x00-\x1f\x7f]", value):
        raise InputError(f"{name} contains invalid characters.")
    return value


def country_code(value: str | None) -> None:
    if value is not None and not _COUNTRY_CODE_RE.fullmatch(value):
        raise InputError("country must be a 2-letter ISO 3166-1 code, e.g. 'FR'.")


def currency(value: str, name: str) -> str:
    code = (value or "").strip().upper()
    if not _CURRENCY_RE.fullmatch(code):
        raise InputError(f"{name} must be a 3-letter ISO 4217 code, e.g. 'USD'.")
    return code


def amount(value: float) -> None:
    if not (isinstance(value, (int, float)) and math.isfinite(value) and 0 < value <= MAX_AMOUNT):
        raise InputError(f"amount must be greater than 0 and at most {MAX_AMOUNT:.0e}.")


def forecast_days(value: int) -> None:
    if not (1 <= value <= MAX_FORECAST_DAYS):
        raise InputError(f"days must be between 1 and {MAX_FORECAST_DAYS}.")
