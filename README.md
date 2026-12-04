# All-in-One Travel MCP Server

<!-- mcp-name: io.github.utkrisht26/travel-mcp -->

A comprehensive [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server for AI-powered travel planning.

Combines **POI discovery** (10M+ places), **multi-modal travel routing**, **weather forecasts**, **currency conversion**, **timezone lookups**, and **country information** — all in one server.

> Only the OpenTripMap API key is required. All other data sources (weather, currency, timezone, country info, routing) are **completely free with no API keys**.

## Features

### 🛠 Tools (14 total)

#### Discovery & Places

| Tool | Description | Use Case |
|------|-------------|----------|
| `geocode_place` | Convert city/destination name → coordinates | First step: find where a destination is |
| `search_places_nearby` | Find POIs within a radius of a point | "What's near the Eiffel Tower?" |
| `search_places_in_area` | Find POIs within a bounding box | Explore a region or neighborhood |
| `autosuggest_places` | Fuzzy search for places by partial name | "Find places matching 'Coloss...'" |
| `get_place_details` | Get full details for a specific place | Rich content for itinerary entries |
| `get_multiple_place_details` | Batch-fetch details for multiple places | Efficiently enrich search results |
| `discover_destination` | **Composite:** geocode + multi-category search | "Show me everything in Barcelona" |
| `get_places_by_category` | Category-specific search with sorting | "Best museums near my hotel" |
| `list_available_categories` | List all available place categories & presets | Know what you can search for |

#### Travel Logistics

| Tool | Description | Data Source |
|------|-------------|-------------|
| `calculate_travel_time` | Travel time & distance across **7 profiles** | OSRM + Haversine heuristics |
| `get_weather_forecast` | Current conditions + multi-day forecast | Open-Meteo (free, no key) |
| `convert_currency` | Currency conversion with live rates | Frankfurter / ECB (free, no key) |
| `get_timezone_info` | Timezone + current local time for coordinates | Offline `timezonefinder` (no API) |
| `get_country_info` | Capital, languages, currencies, population | Bundled REST Countries data (offline, no key) |

### 🚗 Transport Profiles

`calculate_travel_time` supports 7 transport modes:

| Profile | Routing Method | Description |
|---------|---------------|-------------|
| `driving` | OSRM (road network) | Car/taxi route on actual roads |
| `walking` | OSRM (road network) | Pedestrian route |
| `cycling` | OSRM (road network) | Bicycle route |
| `flight` | Haversine + heuristic | Commercial flight (800 km/h + 2.5 hr overhead) |
| `high_speed_train` | Haversine + heuristic | TGV/Shinkansen/ICE (200 km/h + 30 min overhead) |
| `train` | Haversine + heuristic | Standard intercity rail (100 km/h + 20 min overhead) |
| `bus` | Haversine + heuristic | Intercity coach (60 km/h + 15 min overhead) |

### 📚 Resources

| Resource URI | Description |
|-------------|-------------|
| `opentripmap://categories` | Full category taxonomy with descriptions |

### 🏷 Category Presets

Ready-to-use category combinations for common travel themes:

- **sightseeing** — interesting places, cultural and historic sites, monuments
- **nature** — beaches, mountain peaks, parks and gardens, nature reserves
- **culture** — museums, theatres, historic sites, archaeology
- **food_and_drink** — restaurants, cafes, bars, pubs
- **adventure** — sports, climbing, diving, surfing, amusement and water parks
- **religious** — churches, cathedrals, mosques, synagogues, temples
- **family_friendly** — amusements, museums, parks, beaches, nature reserves
- **nightlife** — bars, pubs, theatres, nightclubs
- **shopping** — shops, malls, marketplaces
- **architecture** — bridges, towers, skyscrapers, castles, palaces, lighthouses
- **all_attractions** — a broad mix of the above

Place results include `popularity` (1–3, 3 = most popular; 0 = unrated) and
`cultural_heritage` (true/false).

## Quick Start

### 1. Get a free API key

Register at [dev.opentripmap.org](https://dev.opentripmap.org/register). It is the only
key you need; the other data sources need none.

### 2. Add the server to your MCP client

The server runs locally with [`uvx`](https://docs.astral.sh/uv/) (install `uv` first).
For **Claude Desktop**, add this to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "travel": {
      "command": "uvx",
      "args": ["travel-mcp"],
      "env": {
        "OPENTRIPMAP_API_KEY": "your_api_key_here"
      }
    }
  }
}
```

For **Claude Code**:

```bash
claude mcp add travel --env OPENTRIPMAP_API_KEY=your_api_key_here -- uvx travel-mcp
```

Other clients (Cursor, VS Code, Windsurf, …) take the same command (`uvx travel-mcp`)
and environment variable in their MCP settings.

Without a key, the five non-place tools (travel time, weather, currency, timezone,
country info) still work; the place tools return an error explaining how to add one.

### Run from source

```bash
git clone https://github.com/utkrisht26/travel-mcp
cd travel-mcp
cp .env.example .env        # then add your OpenTripMap key
uv sync
uv run travel-mcp           # or: uv run mcp dev src/travel_mcp/server.py
```

## Example Workflows

### Full Trip Planning

```
1. get_country_info("Japan")                    → Languages, currency, timezones
2. discover_destination("Tokyo")                → Top attractions by category
3. get_weather_forecast(35.68, 139.69, days=7)  → Pack accordingly
4. convert_currency(1000, "USD", "JPY")         → Budget planning
5. get_timezone_info(35.68, 139.69)             → Jet lag awareness
6. calculate_travel_time(..., profile="flight")  → NYC to Tokyo flight estimate
```

### Multi-City Routing

```
1. calculate_travel_time(Paris→London, profile="high_speed_train")  → 2h 13m
2. calculate_travel_time(London→Edinburgh, profile="train")         → ~4h
3. calculate_travel_time(Edinburgh→Dublin, profile="flight")        → ~3h 30m
4. For each city: get_weather_forecast + discover_destination
```

### Neighborhood Exploration

```
1. geocode_place("Shibuya, Tokyo")             → Get coordinates
2. search_places_nearby(lat, lon, radius=2000, kinds="foods") → Restaurants
3. get_multiple_place_details(xids)            → Details for top picks
4. calculate_travel_time(hotel→restaurant, profile="walking")
```

## Data Sources & Attribution

| Source | What it provides | API key | Licence / terms |
|--------|------------------|---------|-----------------|
| [OpenTripMap](https://opentripmap.io/) | 10M+ places worldwide | Free key | Data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL), Wikidata, Wikipedia |
| [OSRM](https://project-osrm.org/) via [FOSSGIS](https://routing.openstreetmap.de/about.html) | Driving, walking and cycling routes | None | Routes © OpenStreetMap contributors (ODbL); light use, max 1 request/s |
| [Open-Meteo](https://open-meteo.com/) | Weather forecasts | None | [CC BY 4.0](https://open-meteo.com/en/license); free API is for non-commercial use |
| [Frankfurter](https://frankfurter.dev/) | Exchange rates (European Central Bank) | None | Free, open source |
| [REST Countries](https://gitlab.com/restcountries/restcountries) data | Country information (bundled) | None, offline | ODbL 1.0, see `src/travel_mcp/data/NOTICE.md` |
| [timezonefinder](https://github.com/jannikmi/timezonefinder) + [tzdata](https://pypi.org/project/tzdata/) | Timezone lookup | None, offline | MIT / Apache-2.0 |
| Haversine math | Flight, train and bus estimates | None | — |

Weather data by [Open-Meteo.com](https://open-meteo.com/). Map data © OpenStreetMap
contributors. If you build this server into a **commercial** product, check each
provider's terms first: Open-Meteo's free API and the FOSSGIS routing servers are
not meant for commercial or heavy use.

### Rate limits

- **OpenTripMap:** about 10 requests per 2 seconds per key. The server paces its own
  requests to stay under this.
- **FOSSGIS routing:** at most 1 request per second; the server spaces routing calls.
- **Open-Meteo free tier:** under 10,000 calls per day.

## Privacy

The server runs on your machine and stores nothing. To answer a request it sends
the parameters of that request to the provider that serves it:

| Provider | Receives |
|----------|----------|
| OpenTripMap | Place names, coordinates, categories, your API key |
| FOSSGIS (OSRM) | Start and end coordinates of routes |
| Open-Meteo | Coordinates for weather |
| Frankfurter | Currency codes and amounts |

Timezone, country and category lookups never leave your machine. Each provider's
own privacy policy applies to the data it receives. Your API key is never written
to the server's logs.

## Development

```bash
uv sync                      # installs the dev tools (pytest, mcp CLI)
uv run pytest                # offline tests, no network or key needed
uv run pytest -m live        # optional: also calls the real APIs (needs a key)
```

CI runs the offline tests on Linux, macOS and Windows.

## Updating the country data

`get_country_info` reads `src/travel_mcp/data/countries.json`, a trimmed copy of the
REST Countries dataset (the public v3.1 API has been retired). To refresh it:

```bash
curl -sSL -o countriesV3.1.json \
  https://gitlab.com/restcountries/restcountries/-/raw/master/src/main/resources/countriesV3.1.json
python scripts/update_country_data.py countriesV3.1.json
```

## License

Code: [MIT](LICENSE).

Bundled country data comes from [REST Countries](https://gitlab.com/restcountries/restcountries),
based on [mledoze/countries](https://github.com/mledoze/countries), and is licensed under the
[Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
See `src/travel_mcp/data/NOTICE.md`.
