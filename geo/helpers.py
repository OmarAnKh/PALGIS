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


def geocode(place: str, box: tuple) -> dict | None:
    """A place name (e.g. «دوار المنارة») -> {"lat", "lon", "name"} from Nominatim, searched only
    inside box (min_lat, min_lon, max_lat, max_lon). None if not found there.
    Raises requests.RequestException if Nominatim cannot be reached."""
    viewbox = f"{box[1]},{box[2]},{box[3]},{box[0]}"   # Nominatim wants lon1,lat1,lon2,lat2
    for hit in _nominatim({"q": place, "viewbox": viewbox, "bounded": 1, "limit": 1}):
        return {"lat": float(hit["lat"]), "lon": float(hit["lon"]), "name": hit.get("name") or place}
    return None


MAX_OUTLINE_KM2 = 150   # bigger = a region, not a locality (the biggest town, Gaza city, is ~37 km2)


def _is_near(geom: dict, lat: float, lon: float, max_m: float) -> bool:
    """True if the point is inside the geometry or within max_m metres of it, and the geometry is not
    bigger than MAX_OUTLINE_KM2."""
    row = one(f"""SELECT ST_DWithin({metric('geom')}, {metric_point('%(lon)s', '%(lat)s')}, %(m)s)
                         AND ST_Area({metric('geom')}) <= %(max_m2)s AS near""",
              {"geom": _gj(geom), "lat": lat, "lon": lon, "m": float(max_m), "max_m2": MAX_OUTLINE_KM2 * 1e6})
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


# Nominatim results that are the outline of a town, village or camp (not a street, a bank or a governorate)
OUTLINE_CLASSES = {"boundary", "place"}
TOO_BIG = {"country", "state", "state_district", "county", "region", "province"}


def _is_locality_outline(hit: dict) -> bool:
    if hit.get("addresstype") in TOO_BIG:
        return False
    return hit.get("category") in OUTLINE_CLASSES or (hit.get("category"), hit.get("type")) == ("landuse",
                                                                                               "residential")


def _boundary_queries(locality: dict) -> list[str]:
    """Names to search: "Bethlehem (Beit Lahm)" -> "Bethlehem", "Beit Lahm"; then the Arabic name.
    Only the name: "Bethlehem, Palestine" also found streets, banks and a university named "Palestine"."""
    name_en = locality.get("name_en", "")
    names = [name_en.split("(")[0].strip()]
    if "(" in name_en:
        names.append(name_en.split("(")[1].rstrip(") "))
    names.append(locality.get("name_ar", ""))
    return [n for n in dict.fromkeys(names) if n]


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
        for q in _boundary_queries(locality):
            for hit in _nominatim({"q": q, "polygon_geojson": 1, "limit": 5, "countrycodes": "ps"}):
                geom = hit.get("geojson")
                if _is_locality_outline(hit) and geom and geom.get("type") in ("Polygon", "MultiPolygon") \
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


# ------------------------------------------------------------------ buildings and roads
MAP_BUILDINGS_LIMIT = 4000   # at most this many footprints are sent to the map (keeps the page fast)


def built_up(study_area: dict, buildings_key: str | None, roads_key: str | None) -> dict:
    """Buildings and roads of the study area, from saved OSM downloads (agent/built_data.py).
    All measured in metres (UTM 36N):
      building_count       buildings whose inside point lies in the area
      footprint_dunams     ground covered by building footprints inside the area (overlaps merged)
      coverage_percent     footprint as % of the study area
      road_km              total road length inside the area, and road_km_by_class per OSM class
    Also GeoJSON FeatureCollections (lon/lat) for the map: "buildings_map" and "roads_map"."""
    params = {"area": _gj(study_area), "bkey": buildings_key or "", "rkey": roads_key or "",
              "limit": MAP_BUILDINGS_LIMIT}
    area_sql = "ST_SetSRID(ST_GeomFromGeoJSON(%(area)s), 4326)"
    b = one(f"""
        WITH area AS (SELECT {area_sql} AS g4326, {metric('area')} AS gm),
             b AS (SELECT ST_Transform(buildings.geom, {METRIC_SRID}) AS gm, buildings.geom AS g4326
                   FROM buildings, area
                   WHERE fetch_key = %(bkey)s AND ST_Intersects(buildings.geom, area.g4326))
        SELECT (SELECT ST_Area(gm) FROM area) AS area_m2,
               count(*) FILTER (WHERE ST_Covers(area.gm, ST_PointOnSurface(b.gm))) AS building_count,
               -- ST_Union merges overlapping footprints first, so shared ground is counted once
               COALESCE(ST_Area(ST_Intersection(ST_Union(b.gm), area.gm)), 0) AS footprint_m2
        FROM area LEFT JOIN b ON true GROUP BY area.gm""", params)
    roads = query(f"""
        WITH area AS (SELECT {area_sql} AS g4326, {metric('area')} AS gm)
        SELECT highway, sum(ST_Length(ST_Intersection(ST_Transform(roads.geom, {METRIC_SRID}), area.gm))) AS m
        FROM roads, area
        WHERE fetch_key = %(rkey)s AND ST_Intersects(roads.geom, area.g4326)
        GROUP BY highway ORDER BY m DESC""", params)
    maps = one(f"""
        WITH area AS (SELECT {area_sql} AS g4326)
        SELECT
          (SELECT json_build_object('type', 'FeatureCollection', 'features', COALESCE(json_agg(json_build_object(
                    'type', 'Feature', 'properties', json_build_object('building', building, 'levels', levels),
                    'geometry', ST_AsGeoJSON(geom, 6)::json)), '[]'::json))
           FROM (SELECT buildings.* FROM buildings, area
                 WHERE fetch_key = %(bkey)s AND ST_Intersects(buildings.geom, area.g4326)
                 LIMIT %(limit)s) x) AS buildings_map,
          (SELECT json_build_object('type', 'FeatureCollection', 'features', COALESCE(json_agg(json_build_object(
                    'type', 'Feature',
                    'properties', json_build_object('highway', highway, 'name', name, 'name_en', name_en),
                    'geometry', ST_AsGeoJSON(ST_Intersection(roads.geom, area.g4326), 6)::json)), '[]'::json))
           FROM roads, area
           WHERE fetch_key = %(rkey)s AND ST_Intersects(roads.geom, area.g4326)) AS roads_map""", params)
    area_m2 = b["area_m2"] or 0
    by_class = {r["highway"]: round(r["m"] / 1000, 2) for r in roads}
    return {"area_dunams": round(area_m2 / DUNAM_M2, 1),
            "building_count": b["building_count"],
            "footprint_dunams": round(b["footprint_m2"] / DUNAM_M2, 1),
            "coverage_percent": round(100 * b["footprint_m2"] / area_m2, 2) if area_m2 else None,
            "road_km": round(sum(r["m"] for r in roads) / 1000, 2),
            "road_km_by_class": by_class,
            "buildings_on_map": len(maps["buildings_map"]["features"]),
            "buildings_map": maps["buildings_map"], "roads_map": maps["roads_map"]}


def nearest_road(point: tuple, roads_key: str, max_m: float = 300) -> dict | None:
    """The mapped road closest to a (lat, lon) point, if one is within max_m metres:
    {"osm_id", "highway", "name", "name_en", "distance_m"} or None."""
    row = one(f"""
        WITH p AS (SELECT ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326) AS g4326,
                          {metric_point('%(lon)s', '%(lat)s')} AS gm)
        SELECT osm_id, highway, name, name_en,
               ST_Distance(ST_Transform(roads.geom, {METRIC_SRID}), p.gm) AS distance_m
        FROM roads, p
        WHERE fetch_key = %(key)s AND ST_DWithin(roads.geom::geography, p.g4326::geography, %(max)s)
        ORDER BY distance_m LIMIT 1""",
              {"lat": float(point[0]), "lon": float(point[1]), "key": roads_key, "max": float(max_m)})
    if row:
        row["distance_m"] = round(row["distance_m"], 1)
    return row


def buildings_near_road(clip_area: dict, roads_key: str, buildings_key: str, distance_m: float,
                        road_name: str | None = None, osm_id: str | None = None) -> dict:
    """Buildings whose footprint touches a buffer of distance_m metres around a road.
    The road = all mapped segments with this name (Arabic or English, partial match) or this osm_id,
    cut to clip_area (so a long road is only taken inside the study area).
    Returns counts (road_km, building_count, footprint_dunams merged) and GeoJSON for the map
    (road, buffer, buildings). road_found is False if no segment matched."""
    params = {"clip": _gj(clip_area), "rkey": roads_key, "bkey": buildings_key, "d": float(distance_m),
              "name": f"%{road_name.strip()}%" if road_name else None, "osm_id": osm_id,
              "limit": MAP_BUILDINGS_LIMIT}
    row = one(f"""
        WITH clip AS (SELECT {metric('clip')} AS gm),
             road AS (
               SELECT ST_Union(ST_Intersection(ST_Transform(r.geom, {METRIC_SRID}), clip.gm)) AS gm,
                      count(*) AS segments
               FROM roads r, clip
               WHERE r.fetch_key = %(rkey)s
                 AND ST_Intersects(ST_Transform(r.geom, {METRIC_SRID}), clip.gm)
                 AND ((%(name)s::text IS NOT NULL AND (r.name ILIKE %(name)s OR r.name_en ILIKE %(name)s))
                      OR (%(osm_id)s::text IS NOT NULL AND r.osm_id = %(osm_id)s))),
             buf AS (SELECT ST_Buffer(road.gm, %(d)s) AS gm FROM road WHERE road.segments > 0),
             b AS (SELECT ST_Transform(x.geom, {METRIC_SRID}) AS gm, x.geom AS g4326
                   FROM buildings x, buf
                   WHERE x.fetch_key = %(bkey)s
                     AND ST_Intersects(x.geom, ST_Transform(buf.gm, 4326))
                     AND ST_Intersects(ST_Transform(x.geom, {METRIC_SRID}), buf.gm))
        SELECT (SELECT segments FROM road) AS segments,
               (SELECT ST_Length(gm) FROM road) AS road_m,
               (SELECT count(*) FROM b) AS building_count,
               (SELECT COALESCE(ST_Area(ST_Union(gm)), 0) FROM b) AS footprint_m2,
               (SELECT ST_AsGeoJSON(ST_Transform(gm, 4326), 6)::json FROM road) AS road_map,
               (SELECT {as_geojson('gm')} FROM buf) AS buffer_map,
               (SELECT json_build_object('type', 'FeatureCollection', 'features', COALESCE(json_agg(
                         json_build_object('type', 'Feature', 'properties', '{{}}'::json,
                                           'geometry', ST_AsGeoJSON(g4326, 6)::json)), '[]'::json))
                FROM (SELECT g4326 FROM b LIMIT %(limit)s) y) AS buildings_map""", params)
    found = bool(row["segments"])
    return {"road_found": found, "road_km": round((row["road_m"] or 0) / 1000, 2) if found else 0,
            "distance_m": distance_m, "building_count": row["building_count"] if found else 0,
            "footprint_dunams": round(row["footprint_m2"] / DUNAM_M2, 1) if found else 0,
            "road_map": row["road_map"] if found else None, "buffer_map": row["buffer_map"] if found else None,
            "buildings_map": row["buildings_map"]}


# ------------------------------------------------------------------ official layers (GeoMOLG)
GEOMETRY_DIM = {"point": 1, "line": 2, "polygon": 3}   # ST_CollectionExtract type numbers
MAP_POINTS_LIMIT = 1000   # at most this many points of an official layer are sent to the map


def summarise_layer(study_area: dict, features: list[dict], geometry: str) -> dict:
    """Features of an official layer (GeoJSON lon/lat, properties "category", "category_en", "name") inside
    the study area, grouped by category and measured in metres (UTM 36N):
      polygon  dunams and % of the study area per category (overlaps inside one category merged)
      line     km inside the area per category
      point    number of features inside the area per category
    "count" = features whose inside point lies in the area (like built_up), "covered_dunams" / "covered_percent"
    = all categories together. "map" = a FeatureCollection (lon/lat) for the map: one clipped shape per category
    for polygons and lines, the points themselves (with names) for points; each has class_index = its row in
    "classes" (the map colours it by that)."""
    params = {"area": _gj(study_area), "dim": GEOMETRY_DIM[geometry], "limit": MAP_POINTS_LIMIT,
              "gjs": [json.dumps(f["geometry"]) for f in features],
              "cats": [str(f["properties"].get("category") or "—") for f in features],
              "cats_en": [str(f["properties"].get("category_en") or "") for f in features],
              "names": [str(f["properties"].get("name") or "") for f in features]}
    row = one(f"""
        WITH area AS (SELECT ST_MakeValid({metric('area')}) AS g),
             f AS (SELECT t.cat, t.cat_en, t.name,
                          ST_MakeValid(ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(t.gj), 4326), {METRIC_SRID})) AS g
                   FROM unnest(%(gjs)s::text[], %(cats)s::text[], %(cats_en)s::text[], %(names)s::text[])
                        AS t(gj, cat, cat_en, name)),
             inside AS (   -- each feature cut to the study area
               SELECT f.cat, f.cat_en, f.name, ST_CollectionExtract(ST_Intersection(f.g, area.g), %(dim)s) AS g,
                      ST_Covers(area.g, ST_PointOnSurface(f.g)) AS counted
               FROM f, area WHERE ST_Intersects(f.g, area.g))
        SELECT (SELECT ST_Area(g) FROM area) AS area_m2,
               (SELECT COALESCE(ST_Area(ST_Union(g)), 0) FROM inside) AS covered_m2,
               (SELECT count(*) FILTER (WHERE counted) FROM inside) AS n,
               (SELECT COALESCE(json_agg(c), '[]'::json) FROM (
                  SELECT cat, max(cat_en) AS cat_en, count(*) FILTER (WHERE counted) AS n,
                         COALESCE(ST_Area(ST_Union(g)), 0) AS m2, COALESCE(ST_Length(ST_Union(g)), 0) AS m,
                         CASE WHEN %(dim)s = 1 THEN NULL ELSE ST_AsGeoJSON(ST_ForcePolygonCCW(ST_Transform(
                              ST_SimplifyPreserveTopology(ST_Union(g), 1), 4326)), 6)::json END AS shape
                  FROM inside GROUP BY cat) c) AS classes,
               (SELECT COALESCE(json_agg(p), '[]'::json) FROM (
                  SELECT cat, name, ST_AsGeoJSON(ST_Transform(g, 4326), 6)::json AS shape
                  FROM inside WHERE %(dim)s = 1 AND counted LIMIT %(limit)s) p) AS points""", params)
    area_m2 = row["area_m2"] or 0
    measure = {"polygon": "m2", "line": "m", "point": "n"}[geometry]
    classes = sorted(row["classes"], key=lambda c: -c[measure])

    def percent(m2: float):
        return round(100 * m2 / area_m2, 1) if area_m2 else None

    out = []
    for c in classes:
        item = {"category": c["cat"], "category_en": c["cat_en"] or "", "count": c["n"]}
        if geometry == "polygon":
            item.update(dunams=round(c["m2"] / DUNAM_M2, 1), percent=percent(c["m2"]))
        elif geometry == "line":
            item["km"] = round(c["m"] / 1000, 2)
        out.append(item)
    index = {c["cat"]: i for i, c in enumerate(classes)}
    if geometry == "point":
        shapes = [{"type": "Feature", "geometry": p["shape"],
                   "properties": {"category": p["cat"], "name": p["name"], "class_index": index.get(p["cat"], 0)}}
                  for p in row["points"]]
    else:
        shapes = [{"type": "Feature", "geometry": c["shape"],
                   "properties": {"category": c["cat"], "category_en": c["cat_en"] or "", "class_index": i}}
                  for i, c in enumerate(classes) if c["shape"]]
    return {"area_dunams": round(area_m2 / DUNAM_M2, 1), "count": row["n"], "classes": out,
            "covered_dunams": round(row["covered_m2"] / DUNAM_M2, 1), "covered_percent": percent(row["covered_m2"]),
            "map": {"type": "FeatureCollection", "features": shapes}}
