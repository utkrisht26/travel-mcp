"""
Optional tests against the real APIs. Skipped by default; run with:

    uv run pytest -m live

Needs network access and a real OPENTRIPMAP_API_KEY (in the environment or .env).
"""

import os

import pytest
from conftest import call
from dotenv import dotenv_values

pytestmark = [pytest.mark.live, pytest.mark.anyio]

REAL_KEY = os.environ.get("OPENTRIPMAP_LIVE_KEY") or dotenv_values(".env").get("OPENTRIPMAP_API_KEY")


@pytest.fixture
def real_key(monkeypatch):
    if not REAL_KEY:
        pytest.skip("no real OpenTripMap key (set OPENTRIPMAP_LIVE_KEY or add it to .env)")
    import travel_mcp.server as server
    from travel_mcp.client import OpenTripMapClient

    monkeypatch.setattr(server, "client", OpenTripMapClient(api_key=REAL_KEY))


async def test_geocode_and_discover(real_key, session):
    is_error, geo = await call(session, "geocode_place", {"name": "Barcelona"})
    assert not is_error and geo["country"] == "ES"
    is_error, data = await call(session, "discover_destination", {"destination": "Kyoto", "categories": "sightseeing", "limit_per_category": 2})
    assert not is_error and data["total_places"] > 0


async def test_walking_differs_from_driving(session):
    args = {"start_lon": 2.3522, "start_lat": 48.8566, "end_lon": 2.2945, "end_lat": 48.8584}
    _, drive = await call(session, "calculate_travel_time", {**args, "profile": "driving"})
    _, walk = await call(session, "calculate_travel_time", {**args, "profile": "walking"})
    assert walk["duration_seconds"] > 2 * drive["duration_seconds"]


async def test_weather_and_currency(session):
    is_error, w = await call(session, "get_weather_forecast", {"lat": 41.39, "lon": 2.16, "days": 2})
    assert not is_error and len(w["daily"]) == 2
    is_error, c = await call(session, "convert_currency", {"amount": 10, "from_currency": "EUR", "to_currency": "USD"})
    assert not is_error and c["converted_amount"] > 0
