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


def run_query(query: str, timeout=TIMEOUT_S) -> list[dict]:
    """Run an Overpass query on the first server that answers. The server that worked is
    tried first next time. Raises requests.RequestException if every server fails."""
    problems = []
    for url in list(SERVERS):
        try:
            r = requests.post(url, data={"data": query}, headers={"User-Agent": USER_AGENT}, timeout=timeout)
            r.raise_for_status()
            data = r.json()                      # a busy server may send an HTML page instead of JSON
            if "error" in data.get("remark", ""):
                # the server stopped the query part-way (timeout / out of memory) and still answers
                # "200 OK" with only SOME elements: never take that as the full answer
                raise ValueError(data["remark"][:80])
            elements = data["elements"]
        except (requests.RequestException, ValueError, KeyError) as e:
            problems.append(f"{url.split('/')[2]}: {type(e).__name__}")
            continue
        SERVERS.remove(url)
        SERVERS.insert(0, url)
        return elements
    raise requests.RequestException("All Overpass servers failed (" + "; ".join(problems) + ")")


def fetch_facilities(facility_type: str, bbox: tuple, timeout=TIMEOUT_S) -> list[dict]:
    """Facilities of one type inside bbox = (min_lat, min_lon, max_lat, max_lon), as points
    (nodes) and areas (ways/relations, with their bounding box in 'bounds')."""
    b = ",".join(f"{v:.6f}" for v in bbox)
    parts = "".join(f'node["{k}"="{v}"]({b});way["{k}"="{v}"]({b});relation["{k}"="{v}"]({b});'
                    for k, v in FACILITY_TAGS[facility_type])
    out = []
    for el in run_query(f"[out:json][timeout:{timeout[1] + 5}];({parts});out center bb tags;", timeout):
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


# ------------------------------------------------------------------ buildings and roads
# Road classes we keep (OSM key "highway"); footpaths, tracks and steps are left out.
ROAD_CLASSES = ("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified",
                "residential", "living_street", "service")
BIG_TIMEOUT_S = (5, 90)   # buildings of a whole town can be several MB


def _line(el: dict) -> list:
    """The [lon, lat] points of a way downloaded with `out geom`."""
    return [[p["lon"], p["lat"]] for p in el.get("geometry", [])]


def fetch_buildings(bbox: tuple) -> list[dict]:
    """Building footprints (closed ways tagged building=*) inside bbox, as GeoJSON polygons.
    Buildings drawn as multipolygon relations (rare here) are left out to keep this simple."""
    b = ",".join(f"{v:.6f}" for v in bbox)
    out = []
    for el in run_query(f'[out:json][timeout:80];way["building"]({b});out geom tags;', BIG_TIMEOUT_S):
        ring = _line(el)
        if len(ring) < 4 or ring[0] != ring[-1]:
            continue          # not a closed outline
        tags = el.get("tags", {})
        out.append({"osm_id": f'way/{el["id"]}', "building": tags.get("building", "yes"),
                    "levels": tags.get("building:levels", ""),
                    "geometry": {"type": "Polygon", "coordinates": [ring]}})
    return out


def fetch_roads(bbox: tuple) -> list[dict]:
    """Road centre lines (ways tagged highway=<one of ROAD_CLASSES>) inside bbox, as GeoJSON lines."""
    b = ",".join(f"{v:.6f}" for v in bbox)
    classes = "|".join(ROAD_CLASSES)
    out = []
    for el in run_query(f'[out:json][timeout:80];way["highway"~"^({classes})$"]({b});out geom tags;',
                        BIG_TIMEOUT_S):
        line = _line(el)
        if len(line) < 2:
            continue
        tags = el.get("tags", {})
        out.append({"osm_id": f'way/{el["id"]}', "highway": tags.get("highway", ""),
                    "name": tags.get("name:ar") or tags.get("name", ""), "name_en": tags.get("name:en", ""),
                    "geometry": {"type": "LineString", "coordinates": line}})
    return out
