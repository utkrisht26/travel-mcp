"""Shared fixtures: an in-memory MCP session and fake upstream APIs."""

import os

# Set before the server module is imported (it reads the key at import time).
os.environ.setdefault("OPENTRIPMAP_API_KEY", "TEST-KEY-1234567890")

import json
import re
from collections.abc import Callable

import httpx
import pytest
from mcp.shared.memory import create_connected_server_and_client_session

import travel_mcp.server as server
from travel_mcp import client as otm
from travel_mcp.currency_client import CurrencyClient
from travel_mcp.weather_client import WeatherClient

API_KEY = os.environ["OPENTRIPMAP_API_KEY"]


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FakeAPI:
    """Routes requests by regex on the URL path and records every request."""

    def __init__(self):
        self.routes: list[tuple[re.Pattern, Callable[[httpx.Request], httpx.Response]]] = []
        self.requests: list[httpx.Request] = []

    def add(self, path_regex: str, response):
        handler = response if callable(response) else (lambda req, r=response: r)
        self.routes.append((re.compile(path_regex), handler))

    def json(self, path_regex: str, payload, status: int = 200):
        self.add(path_regex, lambda req: httpx.Response(status, json=payload))

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        for pattern, fn in self.routes:
            if pattern.search(request.url.path):
                return fn(request)
        return httpx.Response(404, json={"error": "no fake route"})

    def paths(self) -> list[str]:
        return [r.url.path for r in self.requests]


@pytest.fixture
def fake(monkeypatch) -> FakeAPI:
    """Fresh clients for every test, all talking to one FakeAPI."""
    api = FakeAPI()
    transport = httpx.MockTransport(api.handler)

    def wire(obj, base_url):
        obj._client = httpx.AsyncClient(base_url=base_url, transport=transport)
        return obj

    monkeypatch.setattr(server, "client", wire(otm.OpenTripMapClient(api_key=API_KEY), otm.BASE_URL))
    osrm = wire(otm.OSRMClient(), otm.OSRM_BASE_URL)
    monkeypatch.setattr(otm, "OSRM_MIN_INTERVAL", 0.0)
    monkeypatch.setattr(server, "osrm_client", osrm)
    monkeypatch.setattr(server, "weather_client", wire(WeatherClient(), "https://api.open-meteo.com/v1"))
    monkeypatch.setattr(server, "currency_client", wire(CurrencyClient(), "https://api.frankfurter.dev/v1"))
    return api


@pytest.fixture
async def session():
    async with create_connected_server_and_client_session(server.mcp._mcp_server) as s:
        yield s


async def call(session, tool: str, args: dict):
    """Call a tool; return (is_error, parsed JSON or raw text)."""
    result = await session.call_tool(tool, args)
    text = result.content[0].text
    try:
        return result.isError, json.loads(text)
    except json.JSONDecodeError:
        return result.isError, text


def place(xid, name, rate=None, dist=None, lat=41.0, lon=2.0, kinds="museums"):
    """A fake OpenTripMap list item."""
    item = {"xid": xid, "name": name, "kinds": kinds, "point": {"lat": lat, "lon": lon}}
    if rate is not None:
        item["rate"] = rate
    if dist is not None:
        item["dist"] = dist
    return item
