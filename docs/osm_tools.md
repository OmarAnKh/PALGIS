# OSM MCP server: tools and how PalGIS uses them

Server: `jagan-shanmugam/open-streetmap-mcp`, PyPI `osm-mcp-server` **0.1.1**, started as
`osm-mcp-server` (stdio). Tools were listed on first connection (`scripts/check_servers.py` prints them):

| Tool | Arguments | Used by PalGIS? |
|---|---|---|
| `geocode_address` | address | **Yes – place names in route questions** (`fastest_route`; only results inside Palestine are kept; Nominatim limited to Palestine is the fallback). Not for locality boundaries (they need `polygon_geojson=1`, which this tool does not request) |
| `reverse_geocode` | latitude, longitude | No |
| `find_nearby_places` | latitude, longitude, radius, categories, limit | No – nodes only, and it truncates to `limit` before filtering |
| `search_category` | category, min/max latitude/longitude, subcategories | **Yes – all facility lookups** |
| `find_schools_nearby` | latitude, longitude, radius, education_levels | No – also returns kindergartens/universities |
| `get_route_directions` | – | No – routes are computed in our own PostGIS with pgRouting (`geo/routing.py`), on the saved roads, so they work offline and the numbers come from SQL |
| `suggest_meeting_point`, `explore_area`, `analyze_commute`, `find_ev_charging_stations`, `analyze_neighborhood`, `find_parking_facilities` | – | No (out of scope) |

## Mapping our needs to real tools

| Our need | Call |
|---|---|
| Schools | `search_category(category="amenity", subcategories=["school"], bbox)` |
| Health facilities | `search_category("amenity", ["hospital","clinic","doctors"])` + `search_category("healthcare", ["centre"])` |
| Pharmacies | `search_category("amenity", ["pharmacy"])` |
| Parks and playgrounds | `search_category("leisure", ["park","playground"])` |
| Locality polygon | Nominatim directly in `geo/helpers.get_locality_boundary`, then named areas from the Geofabrik extract (`scripts.load_osm --outlines`); saved in `boundaries` |

All four categories are available. **Gap found:** `search_category` asks Overpass for nodes, ways and
relations with `out body`, which returns no coordinates for ways/relations, so it **drops every
facility mapped as an area** (common for schools and parks). We therefore use the allowed fallback
`geo/osm_fallback.py` for ways/relations (`out center bb`), merge with the server's points and
de-duplicate (same name within 100 m, or a point inside an area of the same type).

**Second gap (found 2026-12-04):** overpass-api.de now answers **406 Not Acceptable** to requests
without a User-Agent. osm-mcp-server 0.1.1 sends none and has the overpass-api.de address hard-coded,
so its `search_category` fails every time. Following the ERD's mitigation ("call Overpass from a small
helper"), `agent/osm_data.py` still asks the MCP server first, and when that call fails it takes the
points from `geo/osm_fallback.py` too. The helper sends our own User-Agent and tries several public
Overpass servers in turn (`OVERPASS_URLS` in `.env`; default: overpass-api.de, overpass.private.coffee,
maps.mail.ru), starting with the last one that worked, because the main server is often overloaded
(502 / timeouts). The tool log shows the source of each result («OSM MCP server + Overpass areas»,
«Overpass helper (the OSM MCP server failed)» or «PostGIS cache»). When OSM is switched **off**
(`"enabled": false` or `DISABLE_SERVERS=osm`), there is no fallback: the app says OSM is unavailable
(test question 20).

## Why the model does not call OSM tools directly

The raw OSM results include every OSM tag and can be thousands of tokens, which breaks Groq's
per-minute token limits and would tempt the model to count or measure itself. The agent's
analysis tools (`find_facilities`, `nearest_facilities`, `coverage_gap`, `facility_rates`,
`locality_report` in `agent/tools.py`) call `search_category` through the MCP client, cache the
results in PostGIS (tables `osm_fetch` + `facilities`), do all maths in PostGIS through `geo/helpers.py`,
and return a short summary to the model.
Every call still appears in the tool log.

## Usage policy

Nominatim: own User-Agent, ≤ 1 request/second, results cached (PostGIS table `boundaries`).
Overpass: own User-Agent, results saved in PostGIS (tables `osm_fetch` + `facilities`) and reused for 7 days for
any area inside a saved download; older saved data are used when OpenStreetMap cannot be reached.
`python -m scripts.load_osm` saves facilities and roads for all of Palestine from the Geofabrik extract (run it before a demo). Attribution
"© OpenStreetMap contributors" is always shown on the map and in the report.
