"""OpenStreetMap building footprints and roads, cached in PostGIS (tables feature_fetch,
buildings, roads in geo/db.py). Same idea as agent/osm_data.py for facilities:

1. a saved download whose box COVERS the area and is less than 7 days old is reused;
2. otherwise we download from Overpass (geo/osm_fallback.py) and save it;
3. if Overpass cannot be reached, an older covering download is used (the source says from when).

The rows stay in PostGIS: the tools only get back the download's key, and geo/helpers.built_up
measures them in SQL. (The OSM MCP server has no tool for outlines or lines, so we use Overpass.)
"""
import asyncio
import json

import requests

from agent.mcp_hub import ServerUnavailable
from geo import db, palestine
from geo.osm_fallback import fetch_buildings, fetch_roads

KINDS = ("buildings", "roads")
MAX_AGE_DAYS = 7
BOX = "ST_MakeEnvelope(%(min_lon)s, %(min_lat)s, %(max_lon)s, %(max_lat)s, 4326)"


def _box_params(bbox: tuple) -> dict:
    return {"min_lat": bbox[0], "min_lon": bbox[1], "max_lat": bbox[2], "max_lon": bbox[3]}


def _key(kind: str, bbox: tuple) -> str:
    return f"{kind}:" + ",".join(f"{v:.3f}" for v in bbox)


def saved(kind: str, bbox: tuple, max_age_days: int | None) -> dict | None:
    """The newest saved download of this kind whose box covers bbox: {"fetch_key", "day"} or None.
    max_age_days=None means any age."""
    return db.one(f"""
        SELECT fetch_key, to_char(fetched_at, 'YYYY-MM-DD') AS day FROM feature_fetch
        WHERE kind = %(kind)s AND ST_Covers(bbox, {BOX})
          AND (%(days)s::int IS NULL OR fetched_at > now() - make_interval(days => %(days)s::int))
        ORDER BY fetched_at DESC LIMIT 1""", {"kind": kind, "days": max_age_days, **_box_params(bbox)})


def save(kind: str, bbox: tuple, features: list[dict], clip: bool = False) -> str:
    """Save one download (replacing the same request). Returns its fetch_key.
    clip=True (roads from OpenStreetMap): keep only the roads in Palestine, cut at the outline."""
    key = _key(kind, bbox)
    with db.transaction() as conn:
        conn.execute("DELETE FROM feature_fetch WHERE fetch_key = %(key)s", {"key": key})
        conn.execute(f"INSERT INTO feature_fetch (fetch_key, kind, bbox) VALUES (%(key)s, %(kind)s, {BOX})",
                     {"key": key, "kind": kind, **_box_params(bbox)})
        if kind == "buildings":
            sql = """INSERT INTO buildings (fetch_key, osm_id, building, levels, geom)
                     VALUES (%(key)s, %(osm_id)s, %(building)s, %(levels)s,
                             ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%(geometry)s), 4326)))"""
        else:
            sql = """INSERT INTO roads (fetch_key, osm_id, highway, name, name_en, geom)
                     VALUES (%(key)s, %(osm_id)s, %(highway)s, %(name)s, %(name_en)s,
                             ST_SetSRID(ST_GeomFromGeoJSON(%(geometry)s), 4326))"""
        rows = [{**f, "key": key, "geometry": json.dumps(f["geometry"])} for f in features]
        conn.cursor().executemany(sql, rows)
    if clip:
        palestine.clip_download(kind, key)
    return key


def download(kind: str, bbox: tuple) -> list[dict]:
    """Download one kind from Overpass (raises requests.RequestException if every server fails)."""
    return fetch_buildings(bbox) if kind == "buildings" else fetch_roads(bbox)


async def get_features(kind: str, bbox: tuple) -> tuple[str, str]:
    """(fetch_key, source) of buildings or roads covering bbox; downloads them if needed.
    Raises ServerUnavailable if Overpass fails and nothing older is saved."""
    fresh = saved(kind, bbox, MAX_AGE_DAYS)
    if fresh:
        return fresh["fetch_key"], f"PostGIS (downloaded {fresh['day']})"
    try:
        features = await asyncio.to_thread(download, kind, bbox)
    except requests.RequestException as e:
        old = saved(kind, bbox, max_age_days=None)
        if old:
            return old["fetch_key"], f"PostGIS – saved on {old['day']} (OpenStreetMap unreachable now)"
        raise ServerUnavailable(f"Overpass ({kind}): {e}") from e
    return save(kind, bbox, features, clip=kind == "roads"), "Overpass"


def preload(kind: str, bbox: tuple, features: list[dict] | None = None) -> int:
    """Download one kind for a big area (or take the features already downloaded) and save it
    (scripts/load_osm.py). Roads are clipped to Palestine. Returns the count saved."""
    if features is None:
        features = download(kind, bbox)
    key = save(kind, bbox, features, clip=kind == "roads")
    return db.one(f"SELECT count(*) AS n FROM {kind} WHERE fetch_key = %(key)s", {"key": key})["n"]
