"""Fastest driving route on the mapped OpenStreetMap roads, with pgRouting (inside PostGIS).

How it works (all in SQL, like geo/helpers.py):
1. build_network(roads_key): the roads of one download (table `roads`) are cut at EVERY point
   into short straight pieces (ST_DumpSegments) and saved in `road_edges`. Two roads that meet in
   OpenStreetMap share a point, so their pieces share a node there: that is how junctions connect.
   (We do not cut roads where they only cross, so a bridge is not joined to the road under it.)
   Each node gets a number made from its coordinates (NODE_ID below), so the same point always
   gets the same number. Each piece gets a driving time = length (EPSG:32636) / speed of its class.
2. The nodes are saved in `road_nodes`. pgr_connectedComponents marks the nodes of the biggest
   connected network (in_main); routes start and end at the nearest such node, so we never start
   on a small piece of road that is not connected to anything.
3. fastest_route(...): pgr_dijkstra finds the path with the smallest total time.

Limits (said in every answer): the time is an ESTIMATE from typical speeds per road class, with no
traffic, no traffic lights, no checkpoints, and one-way streets are NOT considered (the saved roads
have no one-way information). Only roads for cars are in the data (no footpaths).
"""
from geo import db
from geo.helpers import METRIC_SRID, metric_point

# Typical urban driving speeds (km/h) per OSM road class: our own estimate for Ramallah / Al-Bireh.
SPEED_KMH = {"motorway": 80, "trunk": 60, "primary": 45, "secondary": 40, "tertiary": 35,
             "unclassified": 30, "residential": 25, "living_street": 10, "service": 15}
DEFAULT_SPEED_KMH = 25
SNAP_MAX_M = 500        # a start/end point must be this close to a mapped road
# Places named in a question are only searched in this box (min_lat, min_lon, max_lat, max_lon):
# the pilot localities + 6 km, the same box scripts/load_osm.py saves roads for.
PILOT_BOX = (31.850, 35.140, 31.963, 35.282)


def in_pilot_box(lat: float, lon: float) -> bool:
    return PILOT_BOX[0] <= lat <= PILOT_BOX[2] and PILOT_BOX[1] <= lon <= PILOT_BOX[3]

# Node number from a point's coordinates (1e-7 degree ≈ 1 cm), e.g. lon 35.2033688, lat 31.9037315
# -> 352033688 * 1,000,000,000 + 319037315. Fits in a bigint for any point in Palestine.
NODE_ID = ("(round(ST_X({p}) * 1e7)::bigint * 1000000000 + round(ST_Y({p}) * 1e7)::bigint)")

# The SQL that pgr_dijkstra reads: the pieces of one download, same time in both directions.
# format(... %L ...) quotes the download key safely inside that SQL text.
EDGES_SQL = ("format('SELECT id, source, target, cost_s AS cost, cost_s AS reverse_cost "
             "FROM road_edges WHERE fetch_key = %%L', %(key)s::text)")


def _speed_case() -> str:
    """SQL CASE giving the speed in km/h for the column `highway`."""
    whens = " ".join(f"WHEN '{cls}' THEN {kmh}" for cls, kmh in SPEED_KMH.items())
    return f"(CASE highway {whens} ELSE {DEFAULT_SPEED_KMH} END)"


def network_ready(roads_key: str) -> bool:
    return db.one("SELECT 1 AS ok FROM road_nodes WHERE fetch_key = %(key)s LIMIT 1", {"key": roads_key}) is not None


def build_network(roads_key: str) -> dict:
    """Build (once) the routing network of one roads download. Returns {"edges", "nodes", "built"}."""
    with db.transaction() as conn:
        if network_ready(roads_key):
            return {**_counts(roads_key), "built": False}
        conn.execute("DELETE FROM road_edges WHERE fetch_key = %(key)s", {"key": roads_key})
        conn.execute(f"""
            INSERT INTO road_edges (fetch_key, id, source, target, highway, name, name_en, length_m, cost_s, geom)
            WITH r AS (SELECT DISTINCT ON (osm_id) highway, name, name_en, geom
                       FROM roads WHERE fetch_key = %(key)s),
                 piece AS (SELECT highway, name, name_en, (ST_DumpSegments(geom)).geom AS g FROM r),
                 measured AS (SELECT *, ST_Length(ST_Transform(g, {METRIC_SRID})) AS len FROM piece)
            SELECT %(key)s, row_number() OVER (),
                   {NODE_ID.format(p='ST_StartPoint(g)')}, {NODE_ID.format(p='ST_EndPoint(g)')},
                   highway, name, name_en, len, len / ({_speed_case()} / 3.6), g
            FROM measured WHERE len > 0""", {"key": roads_key})
        # Every node once, with its connected network; in_main = it belongs to the biggest one.
        conn.execute(f"""
            INSERT INTO road_nodes (fetch_key, id, in_main, geom)
            WITH c AS (SELECT node, component FROM pgr_connectedComponents({EDGES_SQL})),
                 biggest AS (SELECT component FROM c GROUP BY component ORDER BY count(*) DESC LIMIT 1)
            SELECT %(key)s, c.node, c.component = (SELECT component FROM biggest),
                   ST_SetSRID(ST_MakePoint((c.node / 1000000000) / 1e7, (c.node %% 1000000000) / 1e7), 4326)
            FROM c""", {"key": roads_key})
    return {**_counts(roads_key), "built": True}


def _counts(roads_key: str) -> dict:
    return db.one("""SELECT (SELECT count(*) FROM road_edges WHERE fetch_key = %(key)s) AS edges,
                            (SELECT count(*) FROM road_nodes WHERE fetch_key = %(key)s) AS nodes""",
                  {"key": roads_key})


def snap(roads_key: str, points: list[tuple]) -> list[dict | None]:
    """For each (lat, lon) point: the nearest node of the main road network,
    {"node", "distance_m"}, or None if no mapped road is within SNAP_MAX_M."""
    if not points:
        return []
    rows = db.query(f"""
        SELECT t.i, n.id AS node,
               ST_Distance(ST_Transform(n.geom, {METRIC_SRID}), {metric_point('t.lon', 't.lat')}) AS distance_m
        FROM unnest(%(lons)s::float8[], %(lats)s::float8[]) WITH ORDINALITY AS t(lon, lat, i)
        CROSS JOIN LATERAL (
            SELECT id, geom FROM road_nodes
            WHERE fetch_key = %(key)s AND in_main
            ORDER BY geom <-> ST_SetSRID(ST_MakePoint(t.lon, t.lat), 4326) LIMIT 1) n
        ORDER BY t.i""", {"key": roads_key, "lons": [float(p[1]) for p in points],
                          "lats": [float(p[0]) for p in points]})
    found = {r["i"]: r for r in rows}
    out = []
    for i in range(1, len(points) + 1):
        r = found.get(i)
        out.append({"node": r["node"], "distance_m": round(r["distance_m"], 1)}
                   if r and r["distance_m"] <= SNAP_MAX_M else None)
    return out


def fastest_route(roads_key: str, start: tuple, ends: list[tuple]) -> dict:
    """The fastest route from start to whichever of `ends` (lat, lon) is quickest to reach.

    Returns {"found": True, "end_index", "distance_km", "minutes", "start_snap_m", "end_snap_m",
             "streets": [{"name", "name_en", "km"}, ...] in driving order, "line": GeoJSON}
    or {"found": False, "reason": "start_far_from_road" | "end_far_from_road" | "no_path"}."""
    build_network(roads_key)
    snapped = snap(roads_key, [start, *ends])
    start_snap, end_snaps = snapped[0], snapped[1:]
    if start_snap is None:
        return {"found": False, "reason": "start_far_from_road"}
    targets = {s["node"]: i for i, s in enumerate(end_snaps) if s}   # node -> index in ends
    if not targets:
        return {"found": False, "reason": "end_far_from_road"}
    if start_snap["node"] in targets:      # start and end are at the same junction
        i = targets[start_snap["node"]]
        return {"found": True, "end_index": i, "distance_km": 0.0, "minutes": 0.0,
                "start_snap_m": start_snap["distance_m"], "end_snap_m": end_snaps[i]["distance_m"],
                "streets": [], "line": None}
    params = {"key": roads_key, "start": start_snap["node"], "ends": list(targets)}
    best = db.one(f"""
        SELECT end_vid, agg_cost FROM pgr_dijkstra({EDGES_SQL}, %(start)s::bigint, %(ends)s::bigint[],
                                                   directed => false)
        WHERE edge = -1 ORDER BY agg_cost LIMIT 1""", params)
    if not best:
        return {"found": False, "reason": "no_path"}
    params["end"] = best["end_vid"]
    pieces = db.query(f"""
        SELECT p.seq, e.name, e.name_en, e.length_m, e.cost_s
        FROM pgr_dijkstra({EDGES_SQL}, %(start)s::bigint, %(end)s::bigint, directed => false) p
        JOIN road_edges e ON e.fetch_key = %(key)s AND e.id = p.edge
        ORDER BY p.seq""", params)
    line = db.one(f"""
        SELECT ST_AsGeoJSON(ST_LineMerge(ST_Collect(e.geom ORDER BY p.seq)), 6)::json AS line
        FROM pgr_dijkstra({EDGES_SQL}, %(start)s::bigint, %(end)s::bigint, directed => false) p
        JOIN road_edges e ON e.fetch_key = %(key)s AND e.id = p.edge""", params)["line"]
    i = targets[best["end_vid"]]
    return {"found": True, "end_index": i,
            "distance_km": round(sum(p["length_m"] for p in pieces) / 1000, 2),
            "minutes": round(sum(p["cost_s"] for p in pieces) / 60, 1),
            "start_snap_m": start_snap["distance_m"], "end_snap_m": end_snaps[i]["distance_m"],
            "streets": street_list(pieces), "line": line}


def street_list(pieces: list[dict]) -> list[dict]:
    """The streets of a route in driving order, with the km on each (pieces of the same street
    that follow each other are added together; unnamed pieces are kept as "")."""
    streets = []
    for p in pieces:
        name, name_en = p["name"] or "", p["name_en"] or ""
        if streets and streets[-1]["name"] == name and streets[-1]["name_en"] == name_en:
            streets[-1]["m"] += p["length_m"]
        else:
            streets.append({"name": name, "name_en": name_en, "m": p["length_m"]})
    return [{"name": s["name"], "name_en": s["name_en"], "km": round(s["m"] / 1000, 2)} for s in streets]
