"""
Geographic utility functions for timezone lookup, distance calculation,
and travel time estimation.

Uses:
- timezonefinder: Offline timezone lookup from coordinates (no API needed)
- Haversine formula: Great-circle distance between two points
- Speed heuristics: Estimated travel times for flight, train, bus
- Bundled REST Countries snapshot: Offline country information
"""

import functools
import json
import logging
import math
import unicodedata
from datetime import datetime, timezone
from importlib import resources

# Imported eagerly, on the importing (main) thread, on purpose: this pulls in
# numpy's native DLLs. Loading DLLs from a background thread on Windows holds
# the OS loader lock, and any thread the event loop starts meanwhile (e.g. for
# DNS lookups) deadlocks waiting for it. Only the data loading in
# _timezone_finder() is safe to run in the background warm-up thread.
from timezonefinder import TimezoneFinder

from . import validation
from .models import TimezoneInfo, TravelEstimate, CountryInfo

logger = logging.getLogger(__name__)

# Average speeds used for heuristic travel time estimation
SPEED_PROFILES = {
    "flight": {
        "speed_kmh": 800,
        "overhead_minutes": 150,  # Check-in, security, boarding, taxi, customs
        "description": "Commercial flight (avg 800 km/h + 2.5 hrs airport overhead)",
    },
    "high_speed_train": {
        "speed_kmh": 200,
        "overhead_minutes": 30,
        "description": "High-speed rail like TGV, Shinkansen, ICE (avg 200 km/h)",
    },
    "train": {
        "speed_kmh": 100,
        "overhead_minutes": 20,
        "description": "Standard intercity train (avg 100 km/h)",
    },
    "bus": {
        "speed_kmh": 60,
        "overhead_minutes": 15,
        "description": "Intercity bus / coach (avg 60 km/h)",
    },
}



def haversine_distance(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> float:
    """
    Calculate great-circle distance between two points on Earth
    using the Haversine formula.

    Returns distance in kilometers.
    """
    R = 6371.0  # Earth's radius in kilometers

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c


def estimate_travel_time(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    mode: str,
) -> TravelEstimate:
    """
    Estimate travel time between two points using distance and average speed.

    Args:
        lat1, lon1: Origin coordinates
        lat2, lon2: Destination coordinates
        mode: One of 'flight', 'high_speed_train', 'train', 'bus'

    Returns:
        TravelEstimate with distance, duration, and formatted output
    """
    if mode not in SPEED_PROFILES:
        raise ValueError(
            f"Unknown mode '{mode}'. Must be one of: {', '.join(SPEED_PROFILES.keys())}"
        )

    profile = SPEED_PROFILES[mode]
    distance_km = haversine_distance(lat1, lon1, lat2, lon2)

    # Travel time = distance / speed + overhead
    travel_minutes = (distance_km / profile["speed_kmh"]) * 60
    total_minutes = travel_minutes + profile["overhead_minutes"]

    hours = int(total_minutes // 60)
    mins = int(total_minutes % 60)
    if hours > 0:
        duration_formatted = f"{hours} hr {mins} min" if mins else f"{hours} hr"
    else:
        duration_formatted = f"{mins} min"

    return TravelEstimate(
        distance_km=round(distance_km, 1),
        duration_minutes=round(total_minutes),
        duration_formatted=duration_formatted,
        mode=mode,
        mode_description=profile["description"],
        is_estimate=True,
        note="This is a mathematical estimate based on straight-line distance and average speeds. Actual travel time may vary due to routing, stops, layovers, and traffic.",
    )


@functools.cache
def _timezone_finder():
    """Build the TimezoneFinder once; constructing it loads its data files (slow)."""
    return TimezoneFinder()


def get_timezone_for_coordinates(lat: float, lon: float) -> TimezoneInfo:
    """
    Get timezone information for a geographic coordinate using timezonefinder.

    This is an offline lookup — no API call needed.
    """
    tz_name = _timezone_finder().timezone_at(lat=lat, lng=lon)

    if tz_name is None:
        return TimezoneInfo(
            timezone_id="Unknown",
            utc_offset="Unknown",
            current_time="Unknown",
            note="Could not determine timezone for these coordinates (likely ocean).",
        )

    # IANA rules come from the `tzdata` package when the OS has none (Windows).
    from zoneinfo import ZoneInfo

    tz = ZoneInfo(tz_name)
    now = datetime.now(tz)
    utc_offset = now.strftime("%z")
    # Format as UTC+HH:MM
    utc_str = f"UTC{utc_offset[:3]}:{utc_offset[3:]}"

    return TimezoneInfo(
        timezone_id=tz_name,
        utc_offset=utc_str,
        current_time=now.strftime("%Y-%m-%d %H:%M:%S %Z"),
    )


# ── Country info (bundled offline data) ─────────────────────────────


def _normalize(text: str) -> str:
    """Casefold, strip accents and collapse whitespace for name matching."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(stripped.casefold().split())


@functools.cache
def _countries() -> list[dict]:
    """Load the bundled country dataset (see scripts/update_country_data.py)."""
    raw = resources.files(__package__).joinpath("data/countries.json").read_text(encoding="utf-8")
    return json.loads(raw)


def _find_country(query: str) -> dict:
    q = _normalize(query)
    countries = _countries()

    # 1) ISO codes: "JP", "JPN", "us"
    if q.isalpha() and len(q) in (2, 3):
        for c in countries:
            if q in (c["cca2"].casefold(), c["cca3"].casefold()):
                return c

    # 2) Exact name: common, official, native or alternative spellings
    for c in countries:
        names = [c["common"], c["official"], *c["native"], *c["alt"]]
        if q in (_normalize(n) for n in names):
            return c

    # 3) Partial match on common/official names ("korea", "emirates")
    if len(q) >= 3:
        matches = [
            c for c in countries
            if q in _normalize(c["common"]) or q in _normalize(c["official"])
        ]
        if len(matches) == 1:
            return matches[0]
        if matches:
            options = ", ".join(sorted(c["common"] for c in matches)[:8])
            raise ValueError(f"'{query}' matches several countries: {options}. Please be more specific.")

    raise ValueError(f"Country '{query}' not found.")


def get_country_info(country_name: str) -> CountryInfo:
    """
    Get travel-relevant information about a country.

    Uses a bundled snapshot of the REST Countries dataset, so there is no
    network call and no API key.
    """
    country_name = validation.text(country_name, "country_name", max_len=100)
    country = _find_country(country_name)

    currency_list = [
        f"{code} ({info['name']} {info['symbol']})".replace(" )", ")")
        for code, info in country["currencies"].items()
    ]

    return CountryInfo(
        name=country["common"],
        official_name=country["official"],
        country_code=country["cca2"],
        capital=country["capital"][0] if country["capital"] else "N/A",
        currencies=currency_list,
        languages=country["languages"],
        timezones=country["timezones"],
        population=country["population"],
        region=country["region"],
        subregion=country["subregion"],
    )
