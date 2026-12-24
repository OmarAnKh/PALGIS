"""Site finder: rank grid cells for opening a NEW business, from the spatial association rules + other criteria.

Plan and decisions: docs/site_selection_plan.md. In short:
  1. geo/association.analyze() mines the rules (Apriori over grid cells) for the target business.
  2. A cell is ELIGIBLE when at least one rule for the target matches it (all antecedents in the cell,
     lift > 1) and the target is NOT mapped in it.
  3. measure() measures each eligible cell in PostGIS (EPSG:32636): distance to the nearest competitor,
     to the nearest main road, building footprint share, master-plan zone share.
  4. criteria() turns the measurements into 0..1 values (pure Python, below).
  5. rank() = weighted sum (weights shared among the AVAILABLE criteria), cells may not touch,
     top 10, an evidence label per cell. rank() needs no database, so the app can re-rank at once.

Mapped OSM co-occurrence only: not demand, rent, premises or profit. The LLM never computes any of this.
"""
import json

from common.text import normalize

CRITERIA = ("rules", "competition", "roads", "zoning", "buildings")
TOP_N = 10
NEUTRAL = 0.5                # value of a criterion that has no data for ONE cell (flagged in the result)
MIN_SHARE_WITH_DATA = 0.5    # a criterion with data for fewer eligible cells than this is dropped
COMPETITOR_FULL_M = 1000     # a competitor this far (or farther) from the cell centre costs nothing
ROAD_FULL_M = 1000           # a main road farther than this from the cell centre scores 0
MAIN_ROADS = ("trunk", "primary", "secondary", "tertiary")
STREET_SEARCH_M = 300        # name the nearest named street within this distance of the cell centre
GRID_M = 0.01               # intersections snapped to 1 cm (robust against slightly invalid shapes)
STATEMENT_TIMEOUT = "45s"    # like geo/association.analyze: a slow query raises QueryCanceled, never hangs
MIN_ZONED_SHARE = 0.5        # less of the cell inside an approved master plan: zoning is unknown for the cell

# Weight presets in % (rules, competition, roads, zoning, buildings): starting points, the user changes them
PRESETS = {
    "default": (30, 20, 20, 15, 15),
    "cafes": (25, 10, 25, 20, 20),          # they tend to cluster: competition matters less
    "restaurants": (25, 10, 25, 20, 20),
    "clothes": (25, 5, 25, 30, 15),         # shopping streets
    "pharmacies": (25, 30, 15, 15, 15),     # spacing from other pharmacies matters
    "convenience": (25, 25, 10, 10, 30),    # close to homes
    "bakeries": (25, 25, 10, 10, 30),
    "supermarkets": (25, 20, 25, 15, 15),   # car access
    "banks": (25, 15, 25, 25, 10),          # central, commercial zones
    "hairdressers": (30, 20, 15, 15, 20),   # near homes
}

# Master-plan zones (LandUse_Arabic of GeoMOLG) -> how suitable for a shop. Checked in this order; the first
# class with a matching keyword wins; no match = 0 (parks, cemeteries, archaeology, agriculture, wadis, public
# buildings, no-build areas...). Keywords are matched on normalize()d text (أ = ا, ة = ه).
# Streets, paths and parking (value None) are left out: the plan draws them as their own strips, so they would
# hide the zone along them; the zone value of a cell is measured over its non-street part.
ZONE_CLASSES = (
    (None, "street", ("شارع", "طريق", "طرق", "درج", "رصيف", "مواقف", "موقف", "سكة حديد")),
    (1.0, "commercial", ("تجاري", "معارض", "مكاتب", "اداري", "متعدد الاستعمال", "متعددة الاستعمالات", "واجهات",
                         "مركز المدينة", "مركز خدمات", "البلدة القديمة", "مرافق سياحية")),
    (0.5, "dense_housing", ("سكن أ", "سكن ب", "عمارات سكنية", "سكن شعبي", "سكن قائم", "مباني سكنية",
                            "ابنية السكنية", "مخيمات")),
    (0.25, "low_housing", ("سكن", "صناع")),
)
ZONE_CLASS_NAMES = {   # for the app and the report
    "street": {"ar": "شوارع وممرات", "en": "streets and paths"},
    "commercial": {"ar": "تجاري / متعدد الاستعمال", "en": "commercial / mixed use"},
    "dense_housing": {"ar": "سكن كثيف (أ، ب)", "en": "dense housing (A, B)"},
    "low_housing": {"ar": "سكن منخفض الكثافة / صناعي", "en": "low-density housing / industry"},
    "other": {"ar": "غير مخصص للتجارة (طرق، حدائق، مقابر، آثار، زراعي…)",
              "en": "not for shops (roads, parks, cemeteries, archaeology, agriculture…)"},
}
_ZONE_KEYWORDS = [(value, key, tuple(normalize(k) for k in words)) for value, key, words in ZONE_CLASSES]


def zone_class(name: str | None) -> tuple[float | None, str]:
    """(value, class key) of a master-plan zone name, e.g. «تجاري طولي» -> (1.0, "commercial");
    streets -> (None, "street")."""
    text = normalize(name or "")
    for value, key, words in _ZONE_KEYWORDS:
        if any(word in text for word in words):
            return value, key
    return 0.0, "other"


def preset_for(target: str) -> dict:
    """The preset weights of a business type, as {criterion: %}."""
    return dict(zip(CRITERIA, PRESETS.get(target, PRESETS["default"])))


# ------------------------------------------------------------------ 1. eligible cells (pure)
def eligible_cells(analysis: dict) -> list[dict]:
    """Cells where the target is missing and at least one target rule matches, each with its BEST rule
    (highest confidence, then most cells). `analysis` = geo/association.analyze() with a target."""
    rules, cells = analysis.get("rules") or [], {c["id"]: c for c in analysis.get("cells") or []}
    out = []
    for candidate in analysis.get("candidates") or []:
        cell = cells.get(candidate["cell_id"])
        if not cell or not candidate["rule_indices"]:
            continue
        best = max(candidate["rule_indices"], key=lambda i: (rules[i]["confidence"], rules[i]["count"]))
        out.append({"id": cell["id"], "geometry": cell["geometry"], "items": cell["items"],
                    "rule_index": best, "rule_count": len(candidate["rule_indices"]), "rule": rules[best]})
    return out


# ------------------------------------------------------------------ 2. measurements (PostGIS)
CELLS_SQL = """
    cells AS (
        SELECT c.id, ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(c.gj), 4326), 32636) AS geom
        FROM unnest(%(ids)s::text[], %(gjs)s::text[]) AS c(id, gj)
    )"""


def _limited_query(sql: str, params: dict) -> list[dict]:
    """Run one read query with a time limit (raises psycopg.errors.QueryCanceled when it is too slow)."""
    from geo import db
    with db.separate_transaction() as conn:
        conn.execute(f"SET LOCAL statement_timeout = '{STATEMENT_TIMEOUT}'")
        return conn.execute(sql, params).fetchall()


def measure(cells: list[dict], target: str, snapshot_id: int, roads_key: str | None,
            buildings_key: str | None) -> dict:
    """Per cell id: centre (lat, lon), area, distance to the nearest mapped competitor (anywhere in the
    snapshot), to the nearest main road, the nearest named street, and the building footprint (m²)."""
    if not cells:
        return {}
    rows = _limited_query(f"""
        WITH {CELLS_SQL}, centres AS (
            SELECT id, geom, ST_PointOnSurface(geom) AS centre, ST_Area(geom) AS area_m2 FROM cells
        )
        SELECT c.id, ST_Y(ST_Transform(c.centre, 4326)) AS lat, ST_X(ST_Transform(c.centre, 4326)) AS lon,
               c.area_m2,
               (SELECT ST_Distance(ST_Transform(b.geom, 32636), c.centre) FROM business_points b
                WHERE b.snapshot_id = %(snapshot)s AND b.category = %(target)s
                ORDER BY ST_Transform(b.geom, 32636) <-> c.centre LIMIT 1) AS competitor_m,
               CASE WHEN %(roads)s::text IS NULL THEN NULL ELSE (
                   SELECT min(ST_Distance(ST_Transform(r.geom, 32636), c.centre)) FROM (
                       SELECT geom FROM roads r WHERE r.fetch_key = %(roads)s AND r.highway = ANY(%(main)s)
                       ORDER BY r.geom <-> ST_Transform(c.centre, 4326) LIMIT 5) r) END AS road_m,
               street.name AS street, street.name_en AS street_en,
               CASE WHEN %(buildings)s::text IS NULL THEN NULL ELSE (
                   SELECT COALESCE(sum(ST_Area(ST_Intersection(ST_Transform(b.geom, 32636), c.geom, %(grid)s))), 0)
                   FROM buildings b
                   WHERE b.fetch_key = %(buildings)s AND b.geom && ST_Transform(c.geom, 4326)) END AS building_m2
        FROM centres c
        LEFT JOIN LATERAL (
            SELECT r.name, r.name_en FROM roads r
            WHERE %(roads)s::text IS NOT NULL AND r.fetch_key = %(roads)s AND r.name <> ''
              AND r.geom && ST_Transform(ST_Buffer(c.centre, %(street_m)s), 4326)   -- index first
              AND ST_DWithin(ST_Transform(r.geom, 32636), c.centre, %(street_m)s)
            ORDER BY ST_Distance(ST_Transform(r.geom, 32636), c.centre) LIMIT 1
        ) street ON true
    """, {"ids": [c["id"] for c in cells], "gjs": [json.dumps(c["geometry"]) for c in cells],
          "snapshot": snapshot_id, "target": target, "roads": roads_key, "main": list(MAIN_ROADS),
          "buildings": buildings_key, "street_m": STREET_SEARCH_M, "grid": GRID_M})
    return {r["id"]: dict(r) for r in rows}


def measure_zoning(cells: list[dict], zones: list[dict]) -> dict:
    """Per cell id: area inside the approved master plan (m², streets included), its non-street part, the
    zone-value-weighted area, and the (non-street) zone covering most of the cell.
    `zones` = GeoJSON features with properties.category (the zone name)."""
    polygons = [z for z in zones if z.get("geometry") and z["geometry"]["type"] in ("Polygon", "MultiPolygon")]
    if not cells or not polygons:
        return {}
    values = [zone_class(z["properties"].get("category")) for z in polygons]
    rows = _limited_query(f"""
        WITH {CELLS_SQL}, raw AS (
            SELECT ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(z.gj), 4326), 32636) AS geom, z.name, z.v
            FROM unnest(%(zgj)s::text[], %(znames)s::text[], %(zv)s::float8[]) AS z(gj, name, v)
        ), zones AS MATERIALIZED (       -- only zones touching an eligible cell are repaired and measured
            SELECT ST_CollectionExtract(ST_MakeValid(r.geom), 3) AS geom, r.name, r.v FROM raw r
            WHERE EXISTS (SELECT 1 FROM cells c WHERE r.geom && c.geom)
        ), parts AS (
            SELECT c.id, z.name, z.v, ST_Area(ST_Intersection(z.geom, c.geom, %(grid)s)) AS a
            FROM cells c JOIN zones z ON z.geom && c.geom
        )
        SELECT id, sum(a) AS zoned_m2,                                   -- inside the plan (streets too)
               COALESCE(sum(a) FILTER (WHERE v IS NOT NULL), 0) AS land_m2,  -- the non-street part
               COALESCE(sum(a * v) FILTER (WHERE v IS NOT NULL), 0) AS weighted_m2,
               (array_agg(name ORDER BY a DESC) FILTER (WHERE v IS NOT NULL))[1] AS main_zone
        FROM parts WHERE a > 0 GROUP BY id
    """, {"ids": [c["id"] for c in cells], "gjs": [json.dumps(c["geometry"]) for c in cells],
          "zgj": [json.dumps(z["geometry"]) for z in polygons],
          "znames": [z["properties"].get("category") or "" for z in polygons], "zv": [v for v, _ in values],
          "grid": GRID_M})
    return {r["id"]: dict(r) for r in rows}


# ------------------------------------------------------------------ 3. criteria (pure)
def criteria(cells: list[dict], measured: dict, zoning: dict | None, dropped: dict) -> tuple[list[dict], dict]:
    """Each eligible cell with its criteria values (0..1), raw measurements and the criteria it has no data
    for ("neutral", valued NEUTRAL). Criteria with data for too few cells are added to `dropped`
    ({criterion: reason}). Returns (cells, dropped)."""
    out = []
    for cell in cells:
        m = measured.get(cell["id"], {})
        area = m.get("area_m2") or 0
        z = (zoning or {}).get(cell["id"], {})
        zoned_share = min((z.get("zoned_m2") or 0) / area, 1.0) if area else 0.0
        raw = {"lat": m.get("lat"), "lon": m.get("lon"), "street": m.get("street"), "street_en": m.get("street_en"),
               "competitor_m": _round(m.get("competitor_m")), "road_m": _round(m.get("road_m")),
               "building_share": round(m["building_m2"] / area, 4) if area and m.get("building_m2") is not None
               else None,
               "zoned_share": round(zoned_share, 3), "main_zone": z.get("main_zone"),
               "zone_class": zone_class(z.get("main_zone"))[1] if z.get("main_zone") else None}
        values = {"rules": cell["rule"]["confidence"],
                  "competition": 1.0 if raw["competitor_m"] is None else min(raw["competitor_m"] / COMPETITOR_FULL_M, 1.0),
                  "roads": None if raw["road_m"] is None else 1 - min(raw["road_m"] / ROAD_FULL_M, 1.0),
                  "zoning": (z["weighted_m2"] / z["land_m2"]) if zoned_share >= MIN_ZONED_SHARE and z.get("land_m2")
                  else None,
                  "buildings": raw["building_share"]}
        out.append({**cell, "raw": raw, "values": values})

    # buildings: relative to the densest eligible cell; cells with no mapped building count as "no data"
    shares = [c["values"]["buildings"] for c in out if c["values"]["buildings"]]
    top = max(shares) if shares else 0
    for c in out:
        b = c["values"]["buildings"]
        c["values"]["buildings"] = b / top if b and top else None
    dropped = dict(dropped)
    for name in ("roads", "zoning", "buildings"):
        if name in dropped:
            continue
        with_data = sum(c["values"][name] is not None for c in out)
        if not out or with_data < MIN_SHARE_WITH_DATA * len(out):
            dropped[name] = "too_few_cells"
    for c in out:
        for name in CRITERIA:
            if name in dropped:
                c["values"][name] = None
        c["neutral"] = [n for n in CRITERIA if n not in dropped and c["values"][n] is None]
        c["values"] = {n: (round(v, 4) if v is not None else (None if n in dropped else NEUTRAL))
                       for n, v in c["values"].items()}
    return out, dropped


def _round(value):
    return None if value is None else round(value)


# ------------------------------------------------------------------ 4. ranking (pure: the app re-ranks with it)
def effective_weights(weights: dict, dropped: dict) -> dict:
    """The user's weights (any scale) shared among the criteria that are used, summing to 1.
    All zero: equal weights."""
    used = [n for n in CRITERIA if n not in dropped]
    total = sum(max(float(weights.get(n, 0)), 0) for n in used)
    if total <= 0:
        return {n: (1 / len(used) if n in used else 0.0) for n in CRITERIA}
    return {n: (max(float(weights.get(n, 0)), 0) / total if n in used else 0.0) for n in CRITERIA}


# Evidence label thresholds, re-tuned 2026-12-22 for the big-city rules: over 357 best rules (6 places x 7
# businesses, 500 m and 1 km) the confidence quartiles were 0.65 / 0.70-0.75 / 0.80 and the joint city cells
# 21 / 27 / 40, so High is about the top quarter and Low about the bottom quarter.
HIGH_CONFIDENCE, HIGH_CELLS = 0.80, 30
LOW_CONFIDENCE, LOW_CELLS = 0.65, 20


def label(cell: dict, dropped: int = 0) -> str:
    """Evidence label: high / medium / low, from the best rule (confidence, joint city cells) and missing data
    (criteria neutral for this cell, criteria dropped for the whole area)."""
    rule, neutral = cell["rule"], len(cell.get("neutral", []))
    if rule["confidence"] < LOW_CONFIDENCE or rule["count"] < LOW_CELLS or neutral + dropped >= 2:
        return "low"
    if rule["confidence"] >= HIGH_CONFIDENCE and rule["count"] >= HIGH_CELLS and neutral + dropped == 0:
        return "high"
    return "medium"


def _touches(a: str, b: str) -> bool:
    """True if two grid cells (ids "i:j") are the same or neighbours (also diagonally)."""
    (ai, aj), (bi, bj) = (map(int, a.split(":")), map(int, b.split(":")))
    return abs(ai - bi) <= 1 and abs(aj - bj) <= 1


def rank(cells: list[dict], weights: dict, dropped: dict, top_n: int = TOP_N) -> list[dict]:
    """The top cells by weighted score (0-100); chosen cells never touch each other."""
    w = effective_weights(weights, dropped)
    scored = []
    for c in cells:
        score = sum(w[n] * c["values"][n] for n in CRITERIA if c["values"].get(n) is not None)
        scored.append((round(100 * score, 1), c))
    scored.sort(key=lambda sc: (-sc[0], -sc[1]["rule"]["count"], sc[1]["id"]))
    chosen = []
    for score, c in scored:
        if any(_touches(c["id"], other["id"]) for other in chosen):
            continue
        chosen.append({**c, "score": score, "label": label(c, len(dropped))})
        if len(chosen) == top_n:
            break
    return chosen


def table_rows(ranked: list[dict]) -> list[dict]:
    """The ranked cells as rows for the app's table and the report (no geometry)."""
    return [{"rank": i, "cell_id": c["id"], "score": c["score"], "label": c["label"],
             "lat": round(c["raw"]["lat"], 5) if c["raw"]["lat"] is not None else None,
             "lon": round(c["raw"]["lon"], 5) if c["raw"]["lon"] is not None else None,
             "street": c["raw"]["street"], "street_en": c["raw"]["street_en"],
             "antecedent": c["rule"]["antecedent"], "confidence": round(c["rule"]["confidence"], 3),
             "rule_cells": c["rule"]["count"], "rule_count": c["rule_count"],
             "competitor_m": c["raw"]["competitor_m"], "road_m": c["raw"]["road_m"],
             "main_zone": c["raw"]["main_zone"], "zone_class": c["raw"]["zone_class"],
             "building_percent": round(100 * c["raw"]["building_share"], 1)
             if c["raw"]["building_share"] is not None else None,
             "values": c["values"], "neutral": c["neutral"]}
            for i, c in enumerate(ranked, 1)]


def apply_weights(site: dict, weights: dict, source: str) -> dict:
    """Rank the site's cells again with new weights; updates and returns `site` (the stored result)."""
    clean = {n: max(0.0, min(float(weights.get(n, 0)), 100.0)) for n in CRITERIA}
    ranked = rank(site["cells"], clean, site["dropped"])
    site.update({"weights": clean, "weights_source": source,
                 "effective_weights": {n: round(v, 4) for n, v in effective_weights(clean, site["dropped"]).items()},
                 "ranking": table_rows(ranked)})
    return site


def layer_for(site: dict) -> dict:
    """The map layer: the ranked cells (numbered) and the mapped competitors."""
    by_id = {c["id"]: c for c in site["cells"]}
    features = [{"type": "Feature", "geometry": by_id[r["cell_id"]]["geometry"],
                 "properties": {"rank": r["rank"], "score": r["score"], "label": r["label"],
                                "lat": r["lat"], "lon": r["lon"]}}
                for r in site["ranking"] if r["cell_id"] in by_id]
    return {"kind": "site", "target": site["target"], "geojson": {"type": "FeatureCollection", "features": features},
            "competitors": site.get("competitors", [])}


def table_for(site: dict) -> dict:
    """The app's / report's results table (the ranking + what the model and the report must know)."""
    keys = ("target", "cell_size_m", "retried_cell_size", "weights", "weights_source", "effective_weights",
            "dropped", "eligible_count", "competitor_count", "population", "gaza", "rule_source")
    return {"kind": "site", **{k: site.get(k) for k in keys}, "rows": site["ranking"]}


def competitors_in(geometry: dict, target: str, snapshot_id: int, limit: int = 500) -> list[dict]:
    """Mapped competitors (the target category) inside the study area, for the map."""
    from geo import db
    rows = db.query("""
        SELECT name, name_en, ST_Y(geom) AS lat, ST_X(geom) AS lon FROM business_points
        WHERE snapshot_id = %(snapshot)s AND category = %(target)s
          AND ST_Covers(ST_SetSRID(ST_GeomFromGeoJSON(%(area)s), 4326), geom)
        LIMIT %(limit)s""", {"snapshot": snapshot_id, "target": target, "area": json.dumps(geometry),
                             "limit": limit})
    return [{"name": r["name"] or "", "name_en": r["name_en"] or "", "lat": round(r["lat"], 6),
             "lon": round(r["lon"], 6)} for r in rows]
