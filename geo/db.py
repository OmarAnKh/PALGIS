"""PostgreSQL + PostGIS database for PalGIS.

PostGIS does ALL the geometry (distances, areas, buffers, coverage gaps - see geo/helpers.py)
and stores the spatial data we fetch, so it can be opened in QGIS:
  boundaries          locality polygons from OpenStreetMap Nominatim (or an approximate circle)
  osm_fetch           one row per OpenStreetMap request: facility type, bounding box, time
  facilities          the facilities returned by each request (points)
  facilities_latest   view: each facility once (from its most recent request)
  feature_fetch       one row per buildings/roads download: kind, bounding box, time
  buildings           OSM building footprints (polygons)
  roads               OSM road centre lines (lines)
  road_edges          the roads cut at every point into short pieces, with a travel time (for routing)
  road_nodes          the ends of those pieces (junctions); routes start and end at the nearest one

Connection: DATABASE_URL in .env (Docker sets it for you), e.g.
    postgresql://palgis:palgis@localhost:5433/palgis   (from your computer; Docker uses db:5432)

    python -m geo.db                 check the database (PostGIS version, row counts)
    python -m geo.db --clear-cache   delete cached boundaries, facilities, buildings, roads and the road network
"""
import os
import sys
import threading
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

DEFAULT_URL = "postgresql://palgis:palgis@localhost:5433/palgis"
CONNECT_TIMEOUT_S = 5

# Created on first connection (IF NOT EXISTS: safe to run every time).
SCHEMA = """
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS boundaries (
    locality_key text PRIMARY KEY,               -- PCBS code (or English name)
    name_ar      text,
    source       text NOT NULL,                  -- e.g. "OpenStreetMap (Nominatim)"
    approximate  boolean NOT NULL,               -- true = 2 km circle, no real polygon found
    fetched_at   timestamptz NOT NULL DEFAULT now(),
    geom         geometry(MultiPolygon, 4326) NOT NULL
);

CREATE TABLE IF NOT EXISTS osm_fetch (
    fetch_key     text PRIMARY KEY,              -- facility type + rounded bounding box
    facility_type text NOT NULL,
    bbox          geometry(Polygon, 4326) NOT NULL,
    fetched_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS facilities (
    id            bigserial PRIMARY KEY,
    fetch_key     text NOT NULL REFERENCES osm_fetch ON DELETE CASCADE,
    osm_id        text,
    facility_type text NOT NULL,                 -- schools | health | pharmacies | parks
    subtype       text,
    name          text,
    name_en       text,
    bounds        double precision[],            -- [min_lat, min_lon, max_lat, max_lon] if mapped as an area
    geom          geometry(Point, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS facilities_geom_idx ON facilities USING gist (geom);
CREATE INDEX IF NOT EXISTS facilities_fetch_idx ON facilities (fetch_key);

CREATE OR REPLACE VIEW facilities_latest AS
SELECT DISTINCT ON (f.facility_type, f.osm_id) f.*
FROM facilities f JOIN osm_fetch o USING (fetch_key)
ORDER BY f.facility_type, f.osm_id, o.fetched_at DESC;

CREATE TABLE IF NOT EXISTS feature_fetch (
    fetch_key  text PRIMARY KEY,                 -- kind + rounded bounding box
    kind       text NOT NULL,                    -- buildings | roads
    bbox       geometry(Polygon, 4326) NOT NULL,
    fetched_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS buildings (
    id        bigserial PRIMARY KEY,
    fetch_key text NOT NULL REFERENCES feature_fetch ON DELETE CASCADE,
    osm_id    text,
    building  text,                              -- OSM building=* value (yes, house, apartments, ...)
    levels    text,                              -- building:levels if mapped
    geom      geometry(Polygon, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS buildings_geom_idx ON buildings USING gist (geom);
CREATE INDEX IF NOT EXISTS buildings_fetch_idx ON buildings (fetch_key);

CREATE TABLE IF NOT EXISTS roads (
    id        bigserial PRIMARY KEY,
    fetch_key text NOT NULL REFERENCES feature_fetch ON DELETE CASCADE,
    osm_id    text,
    highway   text,                              -- OSM road class (primary, residential, ...)
    name      text,
    name_en   text,
    geom      geometry(LineString, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS roads_geom_idx ON roads USING gist (geom);
CREATE INDEX IF NOT EXISTS roads_fetch_idx ON roads (fetch_key);

-- Road network for routing (built from one roads download by geo/routing.py, then reused).
CREATE TABLE IF NOT EXISTS road_edges (
    fetch_key text NOT NULL REFERENCES feature_fetch ON DELETE CASCADE,
    id        bigint NOT NULL,                   -- piece number inside this download
    source    bigint NOT NULL,                   -- node id of the first point (see geo/routing.py)
    target    bigint NOT NULL,                   -- node id of the last point
    highway   text,
    name      text,
    name_en   text,
    length_m  double precision NOT NULL,         -- measured in EPSG:32636
    cost_s    double precision NOT NULL,         -- estimated driving time in seconds
    geom      geometry(LineString, 4326) NOT NULL,
    PRIMARY KEY (fetch_key, id)
);
CREATE TABLE IF NOT EXISTS road_nodes (
    fetch_key text NOT NULL REFERENCES feature_fetch ON DELETE CASCADE,
    id        bigint NOT NULL,
    in_main   boolean NOT NULL,                  -- true = part of a big connected road network (not a fragment)
    geom      geometry(Point, 4326) NOT NULL,
    PRIMARY KEY (fetch_key, id)
);
CREATE INDEX IF NOT EXISTS road_nodes_geom_idx ON road_nodes USING gist (geom);
CREATE INDEX IF NOT EXISTS road_edges_geom_idx ON road_edges USING gist (geom);

-- Outlines of the West Bank, the Gaza Strip and the 16 governorates (reference data from
-- geo/data/palestine_regions.geojson, loaded by geo/palestine.py; NOT cleared by --clear-cache).
CREATE TABLE IF NOT EXISTS regions (
    key     text PRIMARY KEY,                    -- PS-WB, PS-GZ or GOV-<PCBS table id>
    kind    text NOT NULL,                       -- region | governorate
    name_ar text NOT NULL,
    name_en text NOT NULL,
    region  text NOT NULL,                       -- WB | GZ
    geom    geometry(MultiPolygon, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS regions_geom_idx ON regions USING gist (geom);

-- Offline fallback for the GeoMOLG master-plan land-use layer, loaded from a GeoPackage by
-- scripts/load_master_plan.py (arcgis_server/fallback.py reads it). The live GeoMOLG service closes to
-- the public in the mornings; this local copy keeps master-plan answers working. Reference data (a
-- snapshot), NOT cleared by --clear-cache; reload it to refresh.
CREATE TABLE IF NOT EXISTS master_plan (
    id            bigserial PRIMARY KEY,
    landuse       text,                           -- LandUse_Arabic (the zone, e.g. «سكن ب»)
    community     text,                           -- CommunityName_Arabic
    governorate   text,                           -- GovernorateName_Arabic
    status        text,                           -- Status_Arabic
    approval_year text,                           -- ApprovalYear
    geom          geometry(MultiPolygon, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS master_plan_geom_idx ON master_plan USING gist (geom);

-- Complete category snapshots for association analysis (independent of request caches).
CREATE TABLE IF NOT EXISTS business_snapshots (
    id bigserial PRIMARY KEY,
    downloaded_at timestamptz NOT NULL,
    imported_at timestamptz NOT NULL DEFAULT now(),
    source text NOT NULL,
    catalog_version integer NOT NULL,
    categories text[] NOT NULL,
    coverage geometry(MultiPolygon, 4326) NOT NULL
);
CREATE TABLE IF NOT EXISTS business_points (
    snapshot_id bigint NOT NULL REFERENCES business_snapshots ON DELETE CASCADE,
    osm_id text NOT NULL,
    category text NOT NULL,
    name text,
    name_en text,
    tags jsonb NOT NULL,
    geom geometry(Point, 4326) NOT NULL,
    PRIMARY KEY (snapshot_id, osm_id, category)
);
CREATE INDEX IF NOT EXISTS business_points_geom_idx ON business_points USING gist (geom);
CREATE INDEX IF NOT EXISTS business_points_metric_idx ON business_points USING gist (ST_Transform(geom, 32636));
CREATE INDEX IF NOT EXISTS business_points_category_idx ON business_points (snapshot_id, category);

-- IDW baskets of the businesses of the big West Bank cities, per snapshot (geo/city_rules.py): own categories
-- and the distance to the nearest point of every other category up to 1,000 m. Association rules are mined from
-- these and applied to any study area. (city_baskets = the old grid cells, replaced on 2026-12-24.)
DROP TABLE IF EXISTS city_baskets;
CREATE TABLE IF NOT EXISTS city_idw_baskets (
    snapshot_id bigint PRIMARY KEY REFERENCES business_snapshots ON DELETE CASCADE,
    built_at    timestamptz NOT NULL DEFAULT now(),
    cities      jsonb NOT NULL,                -- [{pcbs_code, name, name_en, population}]
    baskets     jsonb NOT NULL,                -- [{id, own: [category], near: {category: metres}}]
    chance      jsonb NOT NULL DEFAULT '{}'    -- {radius: {"a+b=>c": [mean, max] lift in the shuffles}}
);
ALTER TABLE city_idw_baskets ADD COLUMN IF NOT EXISTS chance jsonb NOT NULL DEFAULT '{}';

-- Saved answers (agent/answer_cache.py): one row per question MEANING, shared by all users, 7 days.
-- Saved heavy steps (agent/step_cache.py): coverage gap, built-up, buildings near road, fastest route.
-- Both are cleared by --clear-cache and are not part of the seed.
CREATE TABLE IF NOT EXISTS answer_cache (
    key           text PRIMARY KEY,              -- sha256 of the canonical meaning (+ map selection)
    data_version  text NOT NULL,                 -- hash of data + prompt + tools: old rows are ignored
    meaning       jsonb NOT NULL,
    question      text NOT NULL,                 -- the first question that was asked (for checking)
    language      text NOT NULL,
    result        jsonb NOT NULL,                -- answer, new_map, model, tool_log, view
    session_after jsonb NOT NULL,                -- study area, last distance, ... after the answer
    created_at    timestamptz NOT NULL DEFAULT now(),
    hits          integer NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS step_cache (
    key        text PRIMARY KEY,                 -- function name + sha256 of its inputs
    step       text NOT NULL,
    result     jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    hits       integer NOT NULL DEFAULT 0
);
"""

# One shared connection for the whole app. The app and the agent use it from different
# threads, so _lock makes sure only one thread talks to the database at a time
# (our queries take milliseconds, so nobody waits long).
_conn: psycopg.Connection | None = None
_lock = threading.RLock()


_pgrouting = [False]   # True once the pgRouting extension is known to work


class DatabaseUnavailable(Exception):
    """PostGIS could not be reached."""


def url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_URL)


def _unavailable(error: Exception) -> DatabaseUnavailable:
    return DatabaseUnavailable(
        "قاعدة البيانات المكانية (PostGIS) غير متاحة / PostGIS is not reachable at "
        f"{url().split('@')[-1]}. Start it with: docker compose up -d db ({type(error).__name__})")


def _connection() -> psycopg.Connection:
    """The shared connection; opened (and the tables created) the first time it is needed."""
    global _conn
    if _conn is None or _conn.closed or _conn.broken:
        try:
            _conn = psycopg.connect(url(), autocommit=True, row_factory=dict_row,
                                    connect_timeout=CONNECT_TIMEOUT_S)
            _conn.execute(SCHEMA)
        except psycopg.OperationalError as e:
            _conn = None
            raise _unavailable(e) from e
    return _conn


def query(sql: str, params: dict | None = None) -> list[dict]:
    """Run one SQL statement and return the rows as a list of dicts (empty list if no rows).
    Parameters are written %(name)s in the SQL and given in the params dict."""
    with _lock:
        for attempt in (1, 2):
            conn = _connection()
            try:
                cur = conn.execute(sql, params)
                return cur.fetchall() if cur.description else []
            except psycopg.OperationalError as e:
                if not conn.broken:
                    raise                   # a real SQL problem, not a lost connection
                if attempt == 2:
                    raise _unavailable(e) from e
                # the database restarted since the last query: reconnect once and try again


def has_pgrouting() -> bool:
    """True if the pgRouting extension (fastest routes) can be used. It is created here and not in
    SCHEMA, so the rest of the app still works with a database image that has no pgRouting."""
    if not _pgrouting[0]:
        try:
            query("CREATE EXTENSION IF NOT EXISTS pgrouting")
            _pgrouting[0] = True
        except psycopg.Error:
            return False
    return True


def one(sql: str, params: dict | None = None) -> dict | None:
    """Run one SQL statement and return the first row as a dict (or None)."""
    rows = query(sql, params)
    return rows[0] if rows else None


@contextmanager
def transaction():
    """Several statements that must succeed or fail together:
        with db.transaction() as conn:
            conn.execute(...); conn.execute(...)"""
    with _lock:
        conn = _connection()
        with conn.transaction():
            yield conn


@contextmanager
def separate_transaction():
    """A transaction on a NEW connection, for long jobs (building the national road network takes
    minutes): the shared connection stays free, so other users are not kept waiting."""
    try:
        conn = psycopg.connect(url(), row_factory=dict_row, connect_timeout=CONNECT_TIMEOUT_S)
    except psycopg.OperationalError as e:
        raise _unavailable(e) from e
    try:
        with conn.transaction():
            yield conn
    finally:
        conn.close()


# ------------------------------------------------------------------ command line
def status() -> dict:
    info = one("SELECT postgis_full_version() AS postgis, version() AS postgres")
    counts = one("""SELECT (SELECT count(*) FROM boundaries) AS boundaries,
                           (SELECT count(*) FROM osm_fetch) AS osm_requests,
                           (SELECT count(*) FROM facilities_latest) AS facilities,
                           (SELECT count(*) FROM buildings) AS buildings,
                           (SELECT count(*) FROM roads) AS roads,
                           (SELECT count(*) FROM road_edges) AS road_edges""")
    return {**info, **counts}


def clear_cache() -> None:
    query("TRUNCATE boundaries, osm_fetch, facilities, feature_fetch, buildings, roads, road_edges, road_nodes,"
          " answer_cache, step_cache")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if "--clear-cache" in sys.argv:
            clear_cache()
            print("Cleared cached boundaries, OSM data and saved answers/steps.")
        s = status()
    except DatabaseUnavailable as e:
        print(e)
        sys.exit(1)
    print("Database:", url().split("@")[-1])
    print("PostgreSQL:", s["postgres"].split(",")[0])
    print("PostGIS:", s["postgis"].split('"')[1] if '"' in s["postgis"] else s["postgis"][:40])
    print(f"Cached: {s['boundaries']} locality boundaries, {s['osm_requests']} OSM requests, "
          f"{s['facilities']} facilities, {s['buildings']} buildings, {s['roads']} roads "
          f"({s['road_edges']} road pieces for routing)")
    print("pgRouting:", "yes" if has_pgrouting() else "NOT available (routes cannot be computed)")
