"""PostgreSQL + PostGIS database for PalGIS.

PostGIS does ALL the geometry (distances, areas, buffers, coverage gaps - see geo/helpers.py)
and stores the spatial data we fetch, so it can be opened in QGIS:
  boundaries          locality polygons from OpenStreetMap Nominatim (or an approximate circle)
  osm_fetch           one row per OpenStreetMap request: facility type, bounding box, time
  facilities          the facilities returned by each request (points)
  facilities_latest   view: each facility once (from its most recent request)

Connection: DATABASE_URL in .env (Docker sets it for you), e.g.
    postgresql://palgis:palgis@localhost:5432/palgis

    python -m geo.db                 check the database (PostGIS version, row counts)
    python -m geo.db --clear-cache   delete cached boundaries and facilities (fetched again on next use)
"""
import os
import sys
import threading
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

DEFAULT_URL = "postgresql://palgis:palgis@localhost:5432/palgis"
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
"""

# One shared connection for the whole app. The app and the agent use it from different
# threads, so _lock makes sure only one thread talks to the database at a time
# (our queries take milliseconds, so nobody waits long).
_conn: psycopg.Connection | None = None
_lock = threading.RLock()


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


# ------------------------------------------------------------------ command line
def status() -> dict:
    info = one("SELECT postgis_full_version() AS postgis, version() AS postgres")
    counts = one("""SELECT (SELECT count(*) FROM boundaries) AS boundaries,
                           (SELECT count(*) FROM osm_fetch) AS osm_requests,
                           (SELECT count(*) FROM facilities_latest) AS facilities""")
    return {**info, **counts}


def clear_cache() -> None:
    query("TRUNCATE boundaries, osm_fetch, facilities")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if "--clear-cache" in sys.argv:
            clear_cache()
            print("Cleared cached boundaries and OSM facilities.")
        s = status()
    except DatabaseUnavailable as e:
        print(e)
        sys.exit(1)
    print("Database:", url().split("@")[-1])
    print("PostgreSQL:", s["postgres"].split(",")[0])
    print("PostGIS:", s["postgis"].split('"')[1] if '"' in s["postgis"] else s["postgis"][:40])
    print(f"Cached: {s['boundaries']} locality boundaries, {s['osm_requests']} OSM requests, "
          f"{s['facilities']} facilities")
