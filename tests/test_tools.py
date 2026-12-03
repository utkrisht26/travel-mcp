"""Tool behaviour over the real MCP protocol, with fake upstream APIs."""

import logging

import httpx
import pytest
from conftest import API_KEY, call, place

import travel_mcp.server as server
from travel_mcp import client as otm

pytestmark = pytest.mark.anyio

GEO_ROME = {"name": "Rome", "country": "IT", "lat": 41.89, "lon": 12.48, "timezone": "Europe/Rome", "status": "OK"}


# ── Protocol surface ────────────────────────────────────────────────


async def test_lists_14_read_only_tools_with_titles(session):
    tools = (await session.list_tools()).tools
    assert len(tools) == 14
    for t in tools:
        assert t.annotations is not None and t.annotations.readOnlyHint is True, t.name
        assert t.annotations.destructiveHint is False, t.name
        assert t.title, t.name
    by_name = {t.name: t for t in tools}
    assert by_name["geocode_place"].inputSchema["properties"]["lang"]["enum"] == ["en", "ru"]
    assert by_name["get_country_info"].annotations.openWorldHint is False


async def test_server_reports_its_own_version():
    from travel_mcp import __version__

    assert server.mcp._mcp_server.version == __version__


async def test_categories_resource(session):
    res = await session.read_resource("opentripmap://categories")
    assert "museums" in res.contents[0].text


# ── Errors are flagged and safe ─────────────────────────────────────


async def test_unknown_place_is_an_error_not_a_crash(fake, session):
    fake.json(r"/geoname$", {"status": "NOT_FOUND", "error": "Name Xyz at not found"})
    is_error, text = await call(session, "geocode_place", {"name": "Xyz"})
    assert is_error
    assert "No place named 'Xyz' was found" in text


async def test_invalid_input_is_rejected_before_any_request(fake, session):
    is_error, text = await call(session, "get_place_details", {"xid": "../../../foo"})
    assert is_error and "Invalid xid" in text
    assert fake.requests == []


async def test_upstream_error_body_and_key_never_reach_the_model(fake, session):
    fake.add(r"/geoname$", lambda req: httpx.Response(401, text=f"bad key, you sent {req.url}"))
    is_error, text = await call(session, "geocode_place", {"name": "Paris"})
    assert is_error
    assert "API key is missing or invalid (401)" in text
    assert API_KEY not in text and "you sent" not in text


async def test_missing_key_gives_setup_instructions(fake, session):
    server.client.api_key = ""
    is_error, text = await call(session, "search_places_nearby", {"lat": 41.0, "lon": 2.0})
    assert is_error and "OPENTRIPMAP_API_KEY is not set" in text
    assert fake.requests == []


async def test_out_of_range_inputs(session):
    for tool, args in [
        ("calculate_travel_time", {"start_lon": 0, "start_lat": 999, "end_lon": 0, "end_lat": 0, "profile": "flight"}),
        ("get_weather_forecast", {"lat": 0, "lon": 0, "days": 30}),
        ("convert_currency", {"amount": -1, "from_currency": "USD", "to_currency": "EUR"}),
        ("search_places_nearby", {"lat": 0, "lon": 0, "limit": 100000}),
    ]:
        is_error, _ = await call(session, tool, args)
        assert is_error, tool


# ── Places ──────────────────────────────────────────────────────────


async def test_category_search_ranks_a_wide_pool(fake, session):
    fake.json(
        r"/radius$",
        [
            place("N1", "Small gallery", rate=1, dist=50, lat=41.000),
            place("N2", "Big museum", rate=7, dist=900, lat=41.001),
            place("N3", "Mid museum", rate=3, dist=300, lat=41.002),
            place("N4", "Big museum", rate=3, dist=905, lat=41.0011),  # duplicate of N2
        ],
    )
    is_error, data = await call(session, "get_places_by_category", {"lat": 41.0, "lon": 2.0, "category": "museums", "limit": 2})
    assert not is_error
    assert [p["name"] for p in data["places"]] == ["Big museum", "Mid museum"]
    assert data["places"][0]["popularity"] == 3 and data["places"][0]["cultural_heritage"] is True
    # Asked OpenTripMap for a wide pool, not just `limit` results.
    assert fake.requests[0].url.params["limit"] == "100"


async def test_preset_names_expand_to_valid_kinds(fake, session):
    fake.json(r"/radius$", [])
    await call(session, "get_places_by_category", {"lat": 41.0, "lon": 2.0, "category": "religious"})
    kinds = fake.requests[0].url.params["kinds"].split(",")
    assert "temples" not in kinds and "buddhist_temples" in kinds


async def test_discover_searches_categories_concurrently_and_skips_failures(fake, session):
    fake.json(r"/geoname$", GEO_ROME)

    def radius(req):
        kind = req.url.params["kinds"]
        if kind == "foods":
            return httpx.Response(400, json={"error": "bad"})
        return httpx.Response(200, json=[place(f"N-{kind}", f"Best {kind}", rate=3)])

    fake.add(r"/radius$", radius)
    is_error, data = await call(
        session, "discover_destination", {"destination": "Rome", "categories": "museums,historic,foods"}
    )
    assert not is_error
    assert set(data["categories_found"]) == {"museums", "historic"}
    assert data["total_places"] == 2


async def test_batch_details_reports_missing_ids(fake, session):
    fake.json(r"/xid/Q1$", {"xid": "Q1", "name": "Found", "rate": "3h"})
    is_error, data = await call(session, "get_multiple_place_details", {"xids": ["Q1", "N404"]})
    assert not is_error
    assert data["fetched"] == 1 and data["not_found"] == ["N404"]
    assert data["places"][0]["popularity"] == 3


# ── Routing, weather, currency ──────────────────────────────────────


@pytest.mark.parametrize("profile,instance", [("driving", "routed-car"), ("walking", "routed-foot"), ("cycling", "routed-bike")])
async def test_routing_uses_the_matching_profile_server(fake, session, profile, instance):
    fake.json(r"/route/v1/", {"code": "Ok", "routes": [{"distance": 4842.0, "duration": 3876.0}]})
    is_error, data = await call(
        session, "calculate_travel_time",
        {"start_lon": 2.35, "start_lat": 48.85, "end_lon": 2.29, "end_lat": 48.86, "profile": profile},
    )
    assert not is_error and data["duration_formatted"] == "1 hr 4 min"
    assert fake.paths()[0].startswith(f"/{instance}/route/v1/driving/")


async def test_heuristic_profiles_need_no_network(fake, session):
    is_error, data = await call(
        session, "calculate_travel_time",
        {"start_lon": 2.35, "start_lat": 48.86, "end_lon": 2.16, "end_lat": 41.39, "profile": "flight"},
    )
    assert not is_error and 800 < data["distance_km"] < 860
    assert fake.requests == []


async def test_currency_conversion(fake, session):
    fake.json(r"/latest$", {"amount": 100.0, "base": "USD", "date": "2026-12-01", "rates": {"JPY": 15987.0}})
    is_error, data = await call(session, "convert_currency", {"amount": 100, "from_currency": "usd", "to_currency": "JPY"})
    assert not is_error and data["converted_amount"] == 15987.0 and data["rate"] == 159.87


# ── Offline tools ───────────────────────────────────────────────────


async def test_timezone_lookup_works_offline(session):
    is_error, data = await call(session, "get_timezone_info", {"lat": 35.68, "lon": 139.69})
    assert not is_error and data["timezone_id"] == "Asia/Tokyo" and data["utc_offset"] == "UTC+09:00"


@pytest.mark.parametrize("query,name", [("Japan", "Japan"), ("JP", "Japan"), ("UK", "United Kingdom"), ("Deutschland", "Germany"), ("Cote d'Ivoire", "Ivory Coast")])
async def test_country_lookup(session, query, name):
    is_error, data = await call(session, "get_country_info", {"country_name": query})
    assert not is_error and data["name"] == name


async def test_country_lookup_ambiguous_and_unknown(session):
    is_error, text = await call(session, "get_country_info", {"country_name": "korea"})
    assert is_error and "North Korea" in text and "South Korea" in text
    is_error, text = await call(session, "get_country_info", {"country_name": "Atlantis"})
    assert is_error and "not found" in text


# ── Logging and rate limiting ───────────────────────────────────────


def test_api_key_is_redacted_from_logs_and_httpx_is_quiet():
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING
    record = logging.LogRecord("x", logging.WARNING, __file__, 1, "url ?apikey=%s", (API_KEY,), None)
    server._RedactSecrets(API_KEY).filter(record)
    assert API_KEY not in record.getMessage() and "***" in record.getMessage()


async def test_opentripmap_limiter_caps_requests_per_window(monkeypatch):
    monkeypatch.setattr(otm, "RATE_LIMIT_REQUESTS", 3)
    monkeypatch.setattr(otm, "RATE_LIMIT_WINDOW", 0.3)
    c = otm.OpenTripMapClient(api_key="k")
    import anyio

    start = anyio.current_time()
    for _ in range(4):
        await c._acquire_slot()
    assert anyio.current_time() - start >= 0.29  # the 4th had to wait for the window
