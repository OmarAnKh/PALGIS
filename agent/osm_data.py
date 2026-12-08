"""Get mapped facilities from OpenStreetMap, with caching in PostGIS.

Points (nodes) come from the existing OSM MCP server's `search_category` tool.
Areas (schools/parks drawn as outlines) come from our Overpass helper geo/osm_fallback.py,
because the MCP server drops them. If the MCP server's call FAILS (e.g. Overpass refuses it),
the points come from the helper too (see docs/osm_tools.md). If OSM is switched OFF
(mcp_servers.json or DISABLE_SERVERS), nothing is fetched: the app says OSM is unavailable.
Results are merged, de-duplicated and saved in the PostGIS tables `osm_fetch` + `facilities`
(see geo/db.py). A saved download is reused for 7 days for any area INSIDE its box; when OpenStreetMap
cannot be reached, an older saved download that covers the area is used instead (and the tool log
says from when). `python -m scripts.load_osm` saves the whole pilot area in one go before a demo.
"""
import asyncio

import requests

from agent.mcp_hub import MCPHub, ServerUnavailable
from geo import db, helpers, palestine
from geo.osm_fallback import FACILITY_TAGS, fetch_facilities

FACILITY_TYPES = list(FACILITY_TAGS)
NAMES_AR = {"schools": "المدارس", "health": "المرافق الصحية", "pharmacies": "الصيدليات",
            "parks": "الحدائق والملاعب"}
NAMES_EN = {"schools": "Schools", "health": "Health facilities", "pharmacies": "Pharmacies",
            "parks": "Parks and playgrounds"}
DEFAULT_GAP_M = {"health": 1000, "schools": 500, "pharmacies": 500, "parks": 500}
MAX_AGE_DAYS = 7  # OSM changes slowly; fetch again after a week


def _bbox_key(facility_type: str, bbox: tuple) -> str:
    return f"{facility_type}:" + ",".join(f"{v:.3f}" for v in bbox)


def bbox_of(geom: dict, margin_m: float = 0) -> tuple:
    """(min_lat, min_lon, max_lat, max_lon) of a lon/lat geometry, grown by margin_m metres."""
    return helpers.bbox(geom, margin_m)


# ------------------------------------------------------------------ PostGIS cache
BOX = "ST_MakeEnvelope(%(min_lon)s, %(min_lat)s, %(max_lon)s, %(max_lat)s, 4326)"  # the bbox as a rectangle


def _box_params(bbox: tuple) -> dict:
    return {"min_lat": bbox[0], "min_lon": bbox[1], "max_lat": bbox[2], "max_lon": bbox[3]}


def _saved(facility_type: str, bbox: tuple, max_age_days: int | None) -> tuple[list[dict], str] | None:
    """Facilities from the newest saved download whose box COVERS this whole bbox (so nothing is
    missing), keeping only those inside the bbox. max_age_days=None means any age.
    Returns (facilities, day of the download) or None."""
    download = db.one(f"""
        SELECT fetch_key, to_char(fetched_at, 'YYYY-MM-DD') AS day FROM osm_fetch
        WHERE facility_type = %(type)s AND ST_Covers(bbox, {BOX})
          AND (%(days)s::int IS NULL OR fetched_at > now() - make_interval(days => %(days)s::int))
        ORDER BY fetched_at DESC LIMIT 1""", {"type": facility_type, "days": max_age_days, **_box_params(bbox)})
    if not download:
        return None
    rows = db.query(f"""
        SELECT name, name_en, facility_type AS type, subtype,
               ST_Y(geom) AS lat, ST_X(geom) AS lon, osm_id, bounds
        FROM facilities WHERE fetch_key = %(key)s AND ST_Intersects(geom, {BOX})
        ORDER BY id""", {"key": download["fetch_key"], **_box_params(bbox)})
    for r in rows:
        if r["bounds"] is None:
            del r["bounds"]  # only facilities mapped as areas have bounds (same as a fresh fetch)
    return rows, download["day"]


def _save(key: str, facility_type: str, bbox: tuple, facilities: list[dict]) -> None:
    """Replace the saved copy of this request (old facilities are deleted with it: ON DELETE CASCADE).
    Facilities outside Palestine are removed (palestine.clip_download), so "nearest" never answers
    with a facility across the Green Line."""
    with db.transaction() as conn:
        conn.execute("DELETE FROM osm_fetch WHERE fetch_key = %(key)s", {"key": key})
        conn.execute(f"INSERT INTO osm_fetch (fetch_key, facility_type, bbox) VALUES (%(key)s, %(type)s, {BOX})",
                     {"key": key, "type": facility_type, **_box_params(bbox)})
        conn.cursor().executemany("""
            INSERT INTO facilities (fetch_key, osm_id, facility_type, subtype, name, name_en, bounds, geom)
            VALUES (%(key)s, %(osm_id)s, %(type)s, %(subtype)s, %(name)s, %(name_en)s, %(bounds)s,
                    ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326))""",
            [{"key": key, "osm_id": f.get("osm_id"), "type": f["type"], "subtype": f.get("subtype", ""),
              "name": f.get("name", ""), "name_en": f.get("name_en", ""), "bounds": f.get("bounds"),
              "lat": float(f["lat"]), "lon": float(f["lon"])} for f in facilities])
    palestine.clip_download("facilities", key)


# ------------------------------------------------------------------ fetching
async def _nodes_from_mcp(hub: MCPHub, facility_type: str, bbox: tuple) -> list[dict]:
    """Points from the OSM MCP server: one search_category call per OSM key."""
    by_key: dict[str, list[str]] = {}
    for key, value in FACILITY_TAGS[facility_type]:
        by_key.setdefault(key, []).append(value)
    out = []
    for key, values in by_key.items():
        res = await hub.acall("osm", "search_category", {
            "category": key, "subcategories": values,
            "min_latitude": bbox[0], "min_longitude": bbox[1],
            "max_latitude": bbox[2], "max_longitude": bbox[3]})
        for r in res.get("results", []):
            tags, c = r.get("tags", {}), r.get("coordinates", {})
            if c.get("latitude") is None:
                continue
            out.append({"name": tags.get("name:ar") or tags.get("name", ""),
                        "name_en": tags.get("name:en", ""), "type": facility_type,
                        "subtype": r.get("subcategory", ""),
                        "lat": c["latitude"], "lon": c["longitude"], "osm_id": f'node/{r.get("id")}'})
    return out


async def get_facilities(hub: MCPHub, facility_type: str, bbox: tuple) -> tuple[list[dict], str]:
    """All mapped facilities of one type in a bounding box, and where they came from (for the
    tool log). Cached in PostGIS. Raises ServerUnavailable if OSM is switched off, or if both
    the OSM MCP server and every Overpass server fail."""
    if hub.status.get("osm") == "disabled":
        raise ServerUnavailable("osm: disabled")
    saved = _saved(facility_type, bbox, MAX_AGE_DAYS)
    if saved:
        return saved[0], f"PostGIS (downloaded {saved[1]})"

    try:                                   # 1. points from the existing OSM MCP server
        nodes, mcp_problem = await _nodes_from_mcp(hub, facility_type, bbox), ""
    except ServerUnavailable as e:
        nodes, mcp_problem = None, str(e)
    try:                                   # 2. our Overpass helper: areas (and points, if needed)
        overpass = await asyncio.to_thread(fetch_facilities, facility_type, bbox)
    except requests.RequestException as e:
        if nodes is None:                  # 3. OpenStreetMap unreachable: older saved data, if it covers the area
            old = _saved(facility_type, bbox, max_age_days=None)
            if old:
                return old[0], f"PostGIS – saved on {old[1]} (OpenStreetMap unreachable now)"
            raise ServerUnavailable(f"OSM MCP server: {mcp_problem[:150]} | Overpass: {e}") from e
        overpass = None

    areas = [f for f in overpass or [] if not f["osm_id"].startswith("node/")]
    if nodes is None:
        nodes = [f for f in overpass if f["osm_id"].startswith("node/")]
        source = "Overpass helper (the OSM MCP server failed)"
    else:
        source = "OSM MCP server" + (" + Overpass areas" if overpass is not None else " (areas unavailable)")
    facilities = helpers.dedupe_facilities(areas + nodes)  # areas first so they keep their bounds
    _save(_bbox_key(facility_type, bbox), facility_type, bbox, facilities)
    return _saved(facility_type, bbox, None)[0], source    # as saved: only those in Palestine


def preload(facility_type: str, bbox: tuple, facilities: list[dict] | None = None) -> int:
    """Download one facility type for a big area straight from Overpass (or take the facilities
    already downloaded) and save it (used by scripts/load_osm.py). Returns how many were saved."""
    if facilities is None:
        facilities = fetch_facilities(facility_type, bbox)
    key = _bbox_key(facility_type, bbox)
    _save(key, facility_type, bbox, helpers.dedupe_facilities(facilities))
    return db.one("SELECT count(*) AS n FROM facilities WHERE fetch_key = %(key)s", {"key": key})["n"]
