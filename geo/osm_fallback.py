"""Our own small Overpass helper (the ERD's mitigation for "the existing OSM server fails").

Why it is needed:
1. The existing OSM MCP server's `search_category` asks Overpass for nodes, ways and relations
   with `out body`, which gives no coordinates for ways/relations, so it silently drops every
   school or park drawn as an outline (an AREA).
2. Since late 2026 overpass-api.de answers "406 Not Acceptable" to requests without a
   User-Agent, and osm-mcp-server 0.1.1 sends none (and always uses overpass-api.de), so its
   search_category can fail completely. Then agent/osm_data.py takes the points from here too.

This helper sends our own User-Agent and tries several public Overpass servers in turn
(OVERPASS_URLS in .env), because the main one is often busy. `out center bb` returns a point
for every facility and, for areas, the centre and bounding box.
"""
import os

import requests

USER_AGENT = "PalGIS-Assistant/1.0 (university student project)"
TIMEOUT_S = (5, 20)   # seconds to connect, seconds to wait for the answer (per server)
DEFAULT_SERVERS = ("https://overpass-api.de/api/interpreter,"
                   "https://overpass.private.coffee/api/interpreter,"
                   "https://maps.mail.ru/osm/tools/overpass/api/interpreter")
SERVERS = [u.strip() for u in os.getenv("OVERPASS_URLS", DEFAULT_SERVERS).split(",") if u.strip()]

# Our facility types -> OSM tags (key, value)
FACILITY_TAGS = {
    "schools": [("amenity", "school")],
    "health": [("amenity", "hospital"), ("amenity", "clinic"), ("amenity", "doctors"),
               ("healthcare", "centre")],
    "pharmacies": [("amenity", "pharmacy")],
    "parks": [("leisure", "park"), ("leisure", "playground")],
}


def run_query(query: str) -> list[dict]:
    """Run an Overpass query on the first server that answers. The server that worked is
    tried first next time. Raises requests.RequestException if every server fails."""
    problems = []
    for url in list(SERVERS):
        try:
            r = requests.post(url, data={"data": query}, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_S)
            r.raise_for_status()
            elements = r.json()["elements"]      # a busy server may send an HTML page instead of JSON
        except (requests.RequestException, ValueError, KeyError) as e:
            problems.append(f"{url.split('/')[2]}: {type(e).__name__}")
            continue
        SERVERS.remove(url)
        SERVERS.insert(0, url)
        return elements
    raise requests.RequestException("All Overpass servers failed (" + "; ".join(problems) + ")")


def fetch_facilities(facility_type: str, bbox: tuple) -> list[dict]:
    """Facilities of one type inside bbox = (min_lat, min_lon, max_lat, max_lon), as points
    (nodes) and areas (ways/relations, with their bounding box in 'bounds')."""
    b = ",".join(f"{v:.6f}" for v in bbox)
    parts = "".join(f'node["{k}"="{v}"]({b});way["{k}"="{v}"]({b});relation["{k}"="{v}"]({b});'
                    for k, v in FACILITY_TAGS[facility_type])
    out = []
    for el in run_query(f"[out:json][timeout:25];({parts});out center bb tags;"):
        point = el.get("center") or ({"lat": el["lat"], "lon": el["lon"]} if "lat" in el else None)
        if not point:
            continue
        tags, bounds = el.get("tags", {}), el.get("bounds")
        facility = {"name": tags.get("name:ar") or tags.get("name", ""), "name_en": tags.get("name:en", ""),
                    "type": facility_type,
                    "subtype": next((tags[k] for k, _ in FACILITY_TAGS[facility_type] if k in tags), ""),
                    "lat": point["lat"], "lon": point["lon"], "osm_id": f'{el["type"]}/{el["id"]}'}
        if el["type"] != "node":   # an area: keep its box so a point inside it is not counted twice
            facility["bounds"] = [bounds["minlat"], bounds["minlon"], bounds["maxlat"], bounds["maxlon"]] \
                if bounds else None
        out.append(facility)
    return out
