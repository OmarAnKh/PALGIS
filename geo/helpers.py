"""Geometry helpers: distances, counts, nearest facilities, coverage gaps.

All geometry is done by PostGIS (SQL in the database), not by Python libraries.

Rule: ALWAYS measure in metres. PostGIS converts WGS84 lon/lat (EPSG:4326) to
UTM zone 36N (EPSG:32636) with ST_Transform before measuring, then back to lon/lat
for the map. 1 dunam = 1,000 m².

A "facility" is a dict: {"name", "type", "lat", "lon", "osm_id", ...}
A "geometry" (study area, circle, gap, ...) is a GeoJSON dict in lon/lat, e.g.
    {"type": "Polygon", "coordinates": [[[35.20, 31.90], [35.21, 31.90], ...]]}
It goes into PostGIS with ST_GeomFromGeoJSON and comes back with ST_AsGeoJSON.
"""
import json
import time

import requests

from common.text import normalize
from geo.db import one, query

METRIC_SRID = 32636   # UTM zone 36N: coordinates in metres, good for Palestine
USER_AGENT = "PalGIS-Assistant/1.0 (university student project; contact: see README)"
DUNAM_M2 = 1000
_last_nominatim_call = [0.0]


# ------------------------------------------------------------------ SQL building blocks
def metric(param: str) -> str:
    """SQL: the GeoJSON query parameter %(param)s (lon/lat) as a geometry in metres (UTM 36N)."""
    return f"ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%({param})s), 4326), {METRIC_SRID})"


def metric_point(lon: str, lat: str) -> str:
    """SQL: a point from lon/lat values as a geometry in metres (UTM 36N)."""
    return f"ST_Transform(ST_SetSRID(ST_MakePoint({lon}, {lat}), 4326), {METRIC_SRID})"


def as_geojson(expr: str) -> str:
    """SQL: a geometry in metres back to lon/lat GeoJSON for the map (NULL if it is empty).
    ST_ForcePolygonCCW orders the rings so holes are drawn as holes."""
    return (f"CASE WHEN ST_IsEmpty({expr}) THEN NULL ELSE "
            f"ST_AsGeoJSON(ST_ForcePolygonCCW(ST_Transform({expr}, 4326)), 7)::json END")


# All facility points as a small table (i = position in the Python list, starting at 1)
FACILITY_POINTS = (f"SELECT t.i, {metric_point('t.lon', 't.lat')} AS geom "
                   "FROM unnest(%(lons)s::float8[], %(lats)s::float8[]) WITH ORDINALITY AS t(lon, lat, i)")


def _gj(geom: dict) -> str:
    """GeoJSON dict -> text for ST_GeomFromGeoJSON."""
    return json.dumps(geom)


def _points(facilities: list[dict]) -> dict:
    """Facility coordinates as two lists (query parameters lons and lats)."""
    return {"lons": [float(f["lon"]) for f in facilities], "lats": [float(f["lat"]) for f in facilities]}


# ------------------------------------------------------------------ basic measures
def distance_m(point_a: tuple, point_b: tuple) -> float:
    """Straight-line distance in metres between two (lat, lon) points."""
    row = one(f"SELECT ST_Distance({metric_point('%(a_lon)s', '%(a_lat)s')}, "
              f"{metric_point('%(b_lon)s', '%(b_lat)s')}) AS m",
              {"a_lat": float(point_a[0]), "a_lon": float(point_a[1]),
               "b_lat": float(point_b[0]), "b_lon": float(point_b[1])})
    return round(row["m"], 1)


def area_dunams(geom: dict) -> float:
    """Area of a lon/lat geometry in dunams."""
    row = one(f"SELECT ST_Area({metric('geom')}) AS m2", {"geom": _gj(geom)})
    return round(row["m2"] / DUNAM_M2, 1)


def circle(lat: float, lon: float, radius_m: float) -> dict:
    """A circle of radius_m metres around a point, returned as lon/lat GeoJSON."""
    shape = "ST_Buffer(" + metric_point("%(lon)s", "%(lat)s") + ", %(r)s, 'quad_segs=32')"
    row = one(f"SELECT {as_geojson(shape)} AS g", {"lat": float(lat), "lon": float(lon), "r": float(radius_m)})
    return row["g"]


def buffer(geom: dict, distance_m: float) -> dict:
    """The geometry grown by distance_m metres on every side (lon/lat GeoJSON)."""
    shape = "ST_Buffer(" + metric("geom") + ", %(d)s)"
    row = one(f"SELECT {as_geojson(shape)} AS g", {"geom": _gj(geom), "d": float(distance_m)})
    return row["g"]


def bbox(geom: dict, margin_m: float = 0) -> tuple:
    """(min_lat, min_lon, max_lat, max_lon) of a lon/lat geometry, grown by margin_m metres."""
    g = f"ST_Transform(ST_Buffer({metric('geom')}, %(m)s), 4326)" if margin_m \
        else "ST_SetSRID(ST_GeomFromGeoJSON(%(geom)s), 4326)"
    row = one(f"WITH b AS (SELECT {g} AS g) "
              "SELECT ST_YMin(g) AS min_lat, ST_XMin(g) AS min_lon, ST_YMax(g) AS max_lat, ST_XMax(g) AS max_lon "
              "FROM b", {"geom": _gj(geom), "m": float(margin_m)})
    return (row["min_lat"], row["min_lon"], row["max_lat"], row["max_lon"])


def centroid(geom: dict) -> tuple:
    """(lat, lon) of the centre of a lon/lat geometry."""
    row = one(f"WITH c AS (SELECT ST_Transform(ST_Centroid({metric('geom')}), 4326) AS g) "
              "SELECT ST_Y(g) AS lat, ST_X(g) AS lon FROM c", {"geom": _gj(geom)})
    return (row["lat"], row["lon"])


def box(min_lon: float, min_lat: float, max_lon: float, max_lat: float) -> dict:
    """A rectangle as a lon/lat GeoJSON polygon (e.g. a drawn area in the tests)."""
    return {"type": "Polygon", "coordinates": [[[min_lon, min_lat], [max_lon, min_lat], [max_lon, max_lat],
                                                [min_lon, max_lat], [min_lon, min_lat]]]}


def per_1000(count: int, population: int) -> float | None:
    """Facilities per 1,000 residents, rounded to 2 decimals."""
    if not population:
        return None
    return round(count * 1000 / population, 2)


# ------------------------------------------------------------------ facilities
def facilities_within(study_area: dict, facilities: list[dict]) -> list[dict]:
    """Facilities whose point lies inside the study area (lon/lat GeoJSON)."""
    if not facilities:
        return []
    rows = query(f"""
        WITH area AS (SELECT {metric('area')} AS geom),
             pts AS ({FACILITY_POINTS})
        SELECT pts.i FROM pts, area
        WHERE ST_Covers(area.geom, pts.geom)
        ORDER BY pts.i""", {"area": _gj(study_area), **_points(facilities)})
    return [facilities[r["i"] - 1] for r in rows]


def facilities_near(study_area: dict, facilities: list[dict], distance_m: float) -> list[dict]:
    """Facilities inside the study area OR within distance_m metres of its edge."""
    if not facilities:
        return []
    rows = query(f"""
        WITH area AS (SELECT {metric('area')} AS geom),
             pts AS ({FACILITY_POINTS})
        SELECT pts.i FROM pts, area
        WHERE ST_DWithin(area.geom, pts.geom, %(d)s)
        ORDER BY pts.i""", {"area": _gj(study_area), "d": float(distance_m), **_points(facilities)})
    return [facilities[r["i"] - 1] for r in rows]


def nearest(point: tuple, facilities: list[dict], n: int = 3) -> list[dict]:
    """The n nearest facilities to a (lat, lon) point, each with 'distance_m', closest first."""
    if not facilities:
        return []
    rows = query(f"""
        WITH pts AS ({FACILITY_POINTS}),
             here AS (SELECT {metric_point('%(lon)s', '%(lat)s')} AS geom)
        SELECT pts.i, round(ST_Distance(pts.geom, here.geom)::numeric, 1)::float8 AS distance_m
        FROM pts, here
        ORDER BY distance_m, pts.i
        LIMIT %(n)s""", {"lat": float(point[0]), "lon": float(point[1]), "n": int(n), **_points(facilities)})
    return [{**facilities[r["i"] - 1], "distance_m": r["distance_m"]} for r in rows]


def add_distances(point: tuple, facilities: list[dict]) -> list[dict]:
    """Return a copy of the facilities with 'distance_m' from point, sorted by distance."""
    return nearest(point, facilities, n=len(facilities))


def dedupe_facilities(facilities: list[dict], max_m: float = 100) -> list[dict]:
    """Count each real facility once.
    Two records are the same facility when they have the same type and
      - the same normalised name and are within max_m metres, or
      - one is a point inside the other's area (bounding box) - e.g. a school
        mapped both as a point and as a building outline."""
    if not facilities:
        return []
    # PostGIS: every pair of facilities closer than max_m metres (positions in the list, from 0)
    close = {(r["a"] - 1, r["b"] - 1) for r in query(f"""
        WITH pts AS ({FACILITY_POINTS})
        SELECT p1.i AS a, p2.i AS b FROM pts p1 JOIN pts p2
          ON p1.i < p2.i AND ST_DWithin(p1.geom, p2.geom, %(max_m)s)""",
        {"max_m": float(max_m), **_points(facilities)})}

    kept: list[tuple[int, dict]] = []   # (position in the input list, facility)
    for i, f in enumerate(facilities):
        duplicate = False
        for j, k in kept:
            if k["type"] != f["type"]:
                continue
            same_name = f.get("name") and normalize(f["name"]) == normalize(k.get("name", ""))
            if same_name and (j, i) in close:
                duplicate = True
            for a, b in ((f, k), (k, f)):
                bb = a.get("bounds")  # [min_lat, min_lon, max_lat, max_lon]
                if bb and bb[0] <= b["lat"] <= bb[2] and bb[1] <= b["lon"] <= bb[3]:
                    duplicate = True
            if duplicate:
                if not k.get("name") and f.get("name"):
                    k["name"] = f["name"]  # keep the better name
                break
        if not duplicate:
            kept.append((i, dict(f)))
    return [k for _, k in kept]


# ------------------------------------------------------------------ coverage gap
def coverage_gap(study_area: dict, facilities: list[dict], distance_m: float) -> dict:
    """Parts of the study area farther than distance_m from every facility.

    Pass facilities up to distance_m OUTSIDE the study area too, so that edge areas
    served by a nearby facility are not wrongly marked as uncovered.
    One PostGIS query: buffer every facility by distance_m, union the circles ("served"),
    subtract them from the study area ("gap"). Returns lon/lat GeoJSON (None if empty)
    plus areas in dunams and % of the study area."""
    row = one(f"""
        WITH area AS (
            SELECT ST_MakeValid({metric('area')}) AS geom),
        served AS (   -- one shape: all circles of distance_m around the facilities
            SELECT ST_Union(ST_Buffer(geom, %(d)s, 'quad_segs=32')) AS geom FROM ({FACILITY_POINTS}) pts),
        result AS (
            SELECT area.geom AS area,
                   CASE WHEN served.geom IS NULL THEN area.geom
                        ELSE ST_Difference(area.geom, served.geom) END AS gap,
                   CASE WHEN served.geom IS NULL THEN ST_GeomFromText('POLYGON EMPTY', {METRIC_SRID})
                        ELSE ST_Intersection(served.geom, area.geom) END AS served
            FROM area, served)
        SELECT ST_Area(area) AS area_m2, ST_Area(gap) AS gap_m2,
               {as_geojson('gap')} AS gap, {as_geojson('served')} AS served
        FROM result""", {"area": _gj(study_area), "d": float(distance_m), **_points(facilities)})
    total = row["area_m2"] / DUNAM_M2
    gap_dunams = row["gap_m2"] / DUNAM_M2
    return {"gap": row["gap"], "served": row["served"],
            "gap_dunams": round(gap_dunams, 1), "area_dunams": round(total, 1),
            "gap_percent": round(100 * gap_dunams / total, 1) if total else 0.0,
            "distance_m": distance_m, "facilities_used": len(facilities)}


# ------------------------------------------------------------------ locality boundary
def _nominatim(params: dict) -> list:
    """Call Nominatim politely: our own User-Agent and at most 1 request per second."""
    wait = 1.0 - (time.time() - _last_nominatim_call[0])
    if wait > 0:
        time.sleep(wait)
    _last_nominatim_call[0] = time.time()
    r = requests.get("https://nominatim.openstreetmap.org/search",
                     params={**params, "format": "jsonv2"}, headers={"User-Agent": USER_AGENT}, timeout=20)
    r.raise_for_status()
    return r.json()


def _is_near(geom: dict, lat: float, lon: float, max_m: float) -> bool:
    """True if the point is inside the geometry or within max_m metres of it."""
    row = one(f"SELECT ST_DWithin({metric('geom')}, {metric_point('%(lon)s', '%(lat)s')}, %(m)s) AS near",
              {"geom": _gj(geom), "lat": lat, "lon": lon, "m": float(max_m)})
    return row["near"]


def _saved_boundary(key: str) -> dict | None:
    row = one("SELECT source, approximate, ST_AsGeoJSON(geom, 7)::json AS geometry "
              "FROM boundaries WHERE locality_key = %(key)s", {"key": key})
    return dict(row) if row else None


def _save_boundary(key: str, name_ar: str, result: dict) -> None:
    # ST_MakeValid fixes self-crossing outlines; ST_CollectionExtract(..., 3) keeps polygons only
    query("""
        INSERT INTO boundaries (locality_key, name_ar, source, approximate, geom)
        VALUES (%(key)s, %(name)s, %(source)s, %(approx)s,
                ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%(geom)s), 4326)), 3)))
        ON CONFLICT (locality_key) DO UPDATE
           SET name_ar = EXCLUDED.name_ar, source = EXCLUDED.source, approximate = EXCLUDED.approximate,
               geom = EXCLUDED.geom, fetched_at = now()""",
          {"key": key, "name": name_ar, "source": result["source"], "approx": result["approximate"],
           "geom": _gj(result["geometry"])})


def get_locality_boundary(locality: dict, fallback_radius_m: float = 2000) -> dict:
    """Locality polygon from OpenStreetMap Nominatim (saved in the PostGIS table `boundaries`).

    `locality` is a match from the PCBS find_locality tool (needs name_en, name_ar, lat, lon).
    If Nominatim has no polygon near the PCBS centre point, we use a circle of
    fallback_radius_m around that point and mark it as APPROXIMATE."""
    key = locality.get("pcbs_code") or locality["name_en"]
    saved = _saved_boundary(key)
    if saved:
        return saved
    lat, lon = float(locality["lat"]), float(locality["lon"])
    result = None
    try:
        for q in (f"{locality['name_en']}, Palestine", locality["name_ar"]):
            for hit in _nominatim({"q": q, "polygon_geojson": 1, "limit": 5}):
                geom = hit.get("geojson")
                if geom and geom.get("type") in ("Polygon", "MultiPolygon") \
                        and _is_near(geom, lat, lon, 2000):  # within 2 km of the PCBS point
                    result = {"geometry": geom, "source": "OpenStreetMap (Nominatim)", "approximate": False}
                    break
            if result:
                break
    except requests.RequestException:
        offline = True  # no internet or rate-limited: use the circle, but don't save it
    else:
        offline = False
    if result is None:
        result = {"geometry": circle(lat, lon, fallback_radius_m),
                  "source": f"دائرة تقريبية نصف قطرها {fallback_radius_m / 1000:g} كم حول مركز التجمع (PCBS)",
                  "approximate": True}
    if offline:
        return result
    _save_boundary(key, locality.get("name_ar", ""), result)
    return _saved_boundary(key)  # as stored (cleaned, MultiPolygon)
