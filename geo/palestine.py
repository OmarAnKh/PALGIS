"""Where is a point: in the West Bank, in the Gaza Strip, or outside Palestine?

The outlines come from OpenStreetMap (saved once by scripts/prepare_localities.py in
geo/data/palestine_regions.geojson, simplified to about 30 m). The first time they are needed they are
copied into the PostGIS table `regions`; the checks below are SQL (ST_DWithin in EPSG:32636).

    region_of(lat, lon)   -> "WB", "GZ" or None
    in_palestine(lat, lon) -> True / False
"""
import json
from pathlib import Path

from geo import db
from geo.helpers import METRIC_SRID

REGIONS_FILE = Path(__file__).resolve().parent / "data" / "palestine_regions.geojson"
EDGE_M = 1000     # a point up to 1 km outside the outline still counts (outlines are simplified)
REGION_NAMES = {"WB": {"ar": "الضفة الغربية", "en": "West Bank"},
                "GZ": {"ar": "قطاع غزة", "en": "Gaza Strip"}}
# Box around all of Palestine (min_lat, min_lon, max_lat, max_lon): used to limit place searches.
PALESTINE_BOX = (31.21, 34.21, 32.56, 35.58)

_loaded = [False]


def ensure_loaded() -> None:
    """Copy the governorate outlines into the `regions` table if it is empty (once per app start),
    then make the two regions by joining their governorates (ST_Union)."""
    if _loaded[0]:
        return
    if db.one("SELECT 1 AS ok FROM regions LIMIT 1") is None:
        features = json.loads(REGIONS_FILE.read_text(encoding="utf-8"))["features"]
        with db.transaction() as conn:
            for f in features:
                p = f["properties"]
                conn.execute("""
                    INSERT INTO regions (key, kind, name_ar, name_en, region, geom)
                    VALUES (%(key)s, 'governorate', %(name_ar)s, %(name_en)s, %(region)s,
                            ST_Multi(ST_CollectionExtract(ST_MakeValid(
                                ST_SetSRID(ST_GeomFromGeoJSON(%(geom)s), 4326)), 3)))""",
                             {**{k: p[k] for k in ("key", "name_ar", "name_en", "region")},
                              "geom": json.dumps(f["geometry"])})
            for region, names in REGION_NAMES.items():
                conn.execute("""
                    INSERT INTO regions (key, kind, name_ar, name_en, region, geom)
                    SELECT %(key)s, 'region', %(ar)s, %(en)s, %(region)s,
                           ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_Union(geom)), 3))
                    FROM regions WHERE kind = 'governorate' AND region = %(region)s""",
                             {"key": f"PS-{region}", "ar": names["ar"], "en": names["en"], "region": region})
    _loaded[0] = True


def region_of(lat: float, lon: float) -> str | None:
    """'WB' (West Bank), 'GZ' (Gaza Strip) or None (outside Palestine)."""
    ensure_loaded()
    row = db.one(f"""
        SELECT region FROM regions
        WHERE kind = 'region'
          AND ST_DWithin(ST_Transform(geom, {METRIC_SRID}),
                         ST_Transform(ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326), {METRIC_SRID}), {EDGE_M})
        ORDER BY ST_Distance(geom, ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)) LIMIT 1""",
                 {"lat": float(lat), "lon": float(lon)})
    return row["region"] if row else None


def in_palestine(lat: float, lon: float) -> bool:
    return region_of(lat, lon) is not None


def outline(region: str | None = None) -> dict:
    """GeoJSON outline of one region ('WB' / 'GZ') or of both (None): for the report's overview map."""
    ensure_loaded()
    row = db.one("SELECT ST_AsGeoJSON(ST_Union(geom), 5)::json AS g FROM regions "
                 "WHERE kind = 'region' AND (%(r)s::text IS NULL OR region = %(r)s)", {"r": region})
    return row["g"]


# ------------------------------------------------------------------ keep only what is in Palestine
CLIP_EDGE_M = 200   # keep what is up to 200 m outside the (simplified) outline

# The outline grown by CLIP_EDGE_M, cut into small parts (ST_Subdivide) so the checks are fast.
_AREA = f"""
    area AS MATERIALIZED (SELECT ST_Transform(ST_Buffer(ST_Transform(ST_Union(geom), {METRIC_SRID}),
                                                        {CLIP_EDGE_M}), 4326) AS g
                          FROM regions WHERE kind = 'region'),
    parts AS MATERIALIZED (SELECT ST_Subdivide(g, 256) AS g FROM area),
    edge AS MATERIALIZED (SELECT ST_Subdivide(ST_Boundary(g), 256) AS g FROM area)"""


def clip_download(kind: str, fetch_key: str) -> int:
    """Delete the facilities / roads of one download that are outside Palestine, and cut the roads
    that cross the outline at the outline. Without this, tiles near the Green Line bring in Israeli
    roads and facilities: a route could go through Israel, and "nearest" could be across the line.
    Returns how many rows are left."""
    ensure_loaded()
    with db.transaction() as conn:
        if kind == "facilities":
            conn.execute(f"""
                WITH {_AREA}
                DELETE FROM facilities f WHERE f.fetch_key = %(key)s
                  AND NOT EXISTS (SELECT 1 FROM parts p WHERE ST_Intersects(f.geom, p.g))""", {"key": fetch_key})
            return conn.execute("SELECT count(*) AS n FROM facilities WHERE fetch_key = %(key)s",
                                {"key": fetch_key}).fetchone()["n"]
        conn.execute(f"""
            WITH {_AREA}
            DELETE FROM roads r WHERE r.fetch_key = %(key)s
              AND NOT EXISTS (SELECT 1 FROM parts p WHERE ST_Intersects(r.geom, p.g))""", {"key": fetch_key})
        # roads that cross the outline: keep only their parts inside (one row per part)
        conn.execute(f"""
            WITH {_AREA},
            crossing AS (DELETE FROM roads r WHERE r.fetch_key = %(key)s
                           AND EXISTS (SELECT 1 FROM edge e WHERE ST_Intersects(r.geom, e.g))
                         RETURNING r.osm_id, r.highway, r.name, r.name_en, r.geom),
            pieces AS (SELECT c.osm_id, c.highway, c.name, c.name_en,
                              (ST_Dump(ST_Intersection(c.geom, (SELECT g FROM area)))).geom AS piece
                       FROM crossing c)
            INSERT INTO roads (fetch_key, osm_id, highway, name, name_en, geom)
            SELECT %(key)s, osm_id || '#' || row_number() OVER (PARTITION BY osm_id), highway, name, name_en, piece
            FROM pieces WHERE GeometryType(piece) = 'LINESTRING'""", {"key": fetch_key})
        return conn.execute("SELECT count(*) AS n FROM roads WHERE fetch_key = %(key)s",
                            {"key": fetch_key}).fetchone()["n"]
