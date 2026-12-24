"""Spatial baskets in PostGIS; small, auditable Apriori calculations in Python.

Every positive-area grid intersection is an observation, INCLUDING empty cells.
Cell assignment uses half-open metric coordinates, so edge points occur once.
Rules describe mapped co-occurrence, not causation or business profitability.

Where the rules come from (rule_source):
  "cities" (the app's default): rules are mined from the stored grid cells of the big West Bank cities
           (geo/city_rules.py) and only APPLIED to the study area, so small places are not too small for rules.
  "local":  rules are mined from the study area's own cells (used to build the city baskets and by the
           west/east holdout evaluation in scripts/evaluate_associations.py).
"""
import json
import math
from itertools import combinations

from geo.business_categories import CATEGORIES, CATALOG_VERSION

MAX_CELLS = 5000
MIN_CELLS = 20
DEFAULT_SUPPORT = 0.02   # 2% of the pooled big-city cells (>= 16 cells at 500 m; chosen 2026-12-22)


def mine_rules(baskets, min_support=0.05, min_confidence=0.6, min_lift=1.1,
               min_count=5, max_items=3):
    """Apriori with single-category consequents; retain counts for every metric."""
    baskets = [frozenset(b) for b in baskets]
    n = len(baskets)
    if not n:
        return []
    required = max(min_count, math.ceil(min_support * n - 1e-12))
    keys = sorted(set().union(*baskets))
    counts = {}
    previous = set()
    for size in range(1, max_items + 1):
        candidates = combinations(keys, size)
        frequent = set()
        for candidate in candidates:
            itemset = frozenset(candidate)
            if size > 1 and any(frozenset(s) not in previous for s in combinations(candidate, size - 1)):
                continue
            count = sum(itemset <= basket for basket in baskets)
            if count >= required:
                counts[itemset] = count
                frequent.add(itemset)
        previous = frequent
        if not previous:
            break
    rules = []
    for items, joint in counts.items():
        if len(items) < 2:
            continue
        for target in sorted(items):
            antecedent = items - {target}
            a, b = counts[antecedent], counts[frozenset({target})]
            confidence, support = joint / a, joint / n
            lift = confidence / (b / n)
            if confidence + 1e-12 < min_confidence or lift + 1e-12 < min_lift:
                continue
            rules.append({"antecedent": sorted(antecedent), "consequent": target,
                          "count": joint, "antecedent_count": a, "consequent_count": b,
                          "support": support, "confidence": confidence, "lift": lift,
                          "leverage": support - a * b / n ** 2})
    return sorted(rules, key=lambda r: (-r["lift"], -r["count"], r["antecedent"], r["consequent"]))


def candidate_cells(cells, rules, target):
    """Evidence only: matching antecedents and no mapped target in the cell."""
    target_rules = [(i, r) for i, r in enumerate(rules)
                    if r["consequent"] == target and r.get("lift", 0) > 1]
    result = []
    for cell in cells:
        items = set(cell["items"])
        if target in items:
            continue
        matches = [i for i, r in target_rules if set(r["antecedent"]) <= items]
        if matches:
            result.append({"cell_id": cell["id"], "rule_indices": matches,
                           "nearest_target_m": cell.get("nearest_target_m")})
    return result


def evaluate_holdout(cells, target, min_support=.05, min_confidence=.6, min_lift=1.1, min_count=5):
    """Exploratory west/east holdout, with a two-column gap to reduce adjacency.

    The baseline ranks by OTHER category presence, never the target label or a
    count containing the target. This evaluates mapped occurrence, not profit.
    """
    columns = sorted({int(c['id'].split(':')[0]) for c in cells})
    if len(columns) < 5:
        return {"status": "insufficient_data"}
    split = columns[min(len(columns) - 1, int(len(columns) * .7))]
    train = [c for c in cells if int(c['id'].split(':')[0]) < split - 1]
    test = [c for c in cells if int(c['id'].split(':')[0]) >= split + 1]
    if len(train) < 20 or len(test) < 10:
        return {"status": "insufficient_data", "train_cells": len(train), "test_cells": len(test)}
    rules = [r for r in mine_rules([c['items'] for c in train], min_support, min_confidence,
                                  min_lift, min_count) if r['consequent'] == target]
    predicted = []
    for cell in test:
        matches = [r for r in rules if set(r['antecedent']) <= set(cell['items'])]
        if matches:
            predicted.append(cell)
    positives = sum(target in c['items'] for c in test)
    if not positives:
        return {"status": "insufficient_data", "reason": "No mapped target in the holdout",
                "train_cells": len(train), "test_cells": len(test)}
    hits = sum(target in c['items'] for c in predicted)
    baseline = sorted(test, key=lambda c: (-len(set(c['items']) - {target}), c['id']))[:len(predicted)]
    baseline_hits = sum(target in c['items'] for c in baseline)
    return {"status": "ok", "train_cells": len(train), "test_cells": len(test),
            "excluded_cells": len(cells) - len(train) - len(test), "rule_count": len(rules),
            "test_target_cells": positives, "predicted_cells": len(predicted),
            "precision": hits / len(predicted) if predicted else None, "recall": hits / positives,
            "baseline": "other-category richness at the same number of predicted cells",
            "baseline_precision": baseline_hits / len(baseline) if baseline else None,
            "baseline_recall": baseline_hits / positives}


def analyze(geometry, categories, cell_size_m=500, min_support=DEFAULT_SUPPORT,
            min_confidence=0.6, min_lift=1.1, min_count=5, target=None, grid_shift=0, rule_source="cities"):
    """One consistent DB snapshot for metadata, baskets, rules and competitors."""
    from geo import db
    if len(set(categories)) != len(categories) or not 2 <= len(categories) <= len(CATEGORIES):
        raise ValueError("Select at least two different categories / اختر فئتين مختلفتين على الأقل")
    if set(categories) - CATEGORIES.keys() or (target and target not in categories):
        raise ValueError("Unknown category or target not selected / فئة غير معروفة أو الهدف غير محدد")
    if cell_size_m not in (250, 500, 1000) or grid_shift not in (0, 0.5):
        raise ValueError("Invalid grid settings / إعدادات شبكة غير صالحة")
    if (not 0 < min_support <= 1 or not 0 <= min_confidence <= 1
            or not 0 <= min_lift <= 100 or not 2 <= min_count <= MAX_CELLS):
        raise ValueError("Invalid rule thresholds / حدود قواعد غير صالحة")
    if rule_source not in ("cities", "local"):
        raise ValueError("Unknown rule source / مصدر قواعد غير معروف")
    db.one("SELECT 1")  # initialize schema before opening the read-only transaction
    city_baskets = None
    if rule_source == "cities":
        from geo import city_rules
        snapshot = db.one("SELECT id FROM business_snapshots ORDER BY id DESC LIMIT 1")
        if snapshot:   # built here, OUTSIDE the read-only transaction below (it writes the stored baskets)
            city_baskets = city_rules.get(snapshot["id"], cell_size_m, grid_shift)
    with db.separate_transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '45s'")
        return _analyze(conn, geometry, categories, cell_size_m, min_support,
                        min_confidence, min_lift, min_count, target, grid_shift, city_baskets)


def _analyze(conn, geometry, categories, size, support, confidence, lift, min_count, target, shift,
             city_baskets=None):
    """city_baskets = the stored big-city cells (geo/city_rules.get) to mine the rules from; None = the
    study area's own cells."""
    snapshot = conn.execute("""
        SELECT id, downloaded_at::text, imported_at::text, categories, source, catalog_version
        FROM business_snapshots ORDER BY id DESC LIMIT 1
    """).fetchone()
    if not snapshot or snapshot["catalog_version"] != CATALOG_VERSION:
        return {"status": "data_required", "load_command":
                "docker compose run --rm app python -m scripts.load_businesses"}
    if not set(categories) <= set(snapshot["categories"]):
        return {"status": "data_required", "load_command":
                "docker compose run --rm app python -m scripts.load_businesses"}
    params = {"area": json.dumps(geometry), "snapshot": snapshot["id"], "size": size,
              "categories": categories, "shift": shift * size, "target": target}
    area_sql = """
        WITH requested AS (
            SELECT ST_SetSRID(ST_GeomFromGeoJSON(%(area)s), 4326) AS geom
        ), area AS (
            SELECT ST_SnapToGrid(ST_Transform(ST_CollectionExtract(
                   ST_Intersection(r.geom, s.coverage), 3), 32636), 0.001) AS geom
            FROM requested r, business_snapshots s WHERE s.id = %(snapshot)s
        )
    """
    valid = conn.execute("""SELECT ST_IsValid(g) AS valid,
        ST_GeometryType(g) AS kind, ST_Area(ST_Transform(g, 32636)) AS area_m2
        FROM (SELECT ST_SetSRID(ST_GeomFromGeoJSON(%(area)s), 4326) AS g) q""", params).fetchone()
    if not valid["valid"] or valid["kind"] not in ("ST_Polygon", "ST_MultiPolygon"):
        raise ValueError("A valid polygon is required / يلزم مضلع صالح")
    if valid["area_m2"] > 250_000_000:
        raise ValueError("Select an area smaller than 250 km² / اختر منطقة أصغر من 250 كم²")
    bounds = conn.execute(area_sql + """
        SELECT ST_IsEmpty(geom) AS empty,
               (ceil((ST_XMax(geom)-ST_XMin(geom)) / %(size)s) + 2) *
               (ceil((ST_YMax(geom)-ST_YMin(geom)) / %(size)s) + 2) AS estimated_cells,
               ST_Area(geom) AS area_m2
        FROM area
    """, params).fetchone()
    if bounds["empty"]:
        raise ValueError("Study area is outside snapshot coverage / المنطقة خارج تغطية البيانات")
    if bounds["estimated_cells"] > MAX_CELLS:
        raise ValueError("Too many cells: reduce the area or increase cell size / قلّل المنطقة أو كبّر الخلايا")
    rows = conn.execute(area_sql + """
        , grid AS (
            SELECT g.i, g.j, ST_Intersection(a.geom,
                   ST_Translate(g.geom, %(shift)s, %(shift)s)) AS geom
            FROM area a CROSS JOIN LATERAL ST_SquareGrid(%(size)s,
                 ST_Translate(a.geom, -%(shift)s, -%(shift)s)) g
        ), cells AS (
            SELECT i, j, ST_CollectionExtract(geom, 3) AS geom FROM grid
            WHERE NOT ST_IsEmpty(geom) AND ST_Area(geom) > 0
        ), points AS MATERIALIZED (
            SELECT b.osm_id, b.category, ST_SnapToGrid(ST_Transform(b.geom, 32636), 0.001) AS geom
            FROM business_points b, area a
            WHERE b.snapshot_id = %(snapshot)s AND b.category = ANY(%(categories)s)
              AND ST_Covers(ST_Transform(a.geom, 4326), b.geom)
        ), assigned AS (
            SELECT p.osm_id, p.category, chosen.i, chosen.j
            FROM points p CROSS JOIN LATERAL (
                SELECT c.i, c.j FROM cells c
                WHERE c.geom && p.geom AND ST_Covers(c.geom, p.geom)
                ORDER BY (c.i = floor((ST_X(p.geom) - %(shift)s) / %(size)s)
                      AND c.j = floor((ST_Y(p.geom) - %(shift)s) / %(size)s)) DESC, c.i, c.j
                LIMIT 1
            ) chosen
        )
        SELECT c.i::text || ':' || c.j::text AS id,
               ST_AsGeoJSON(ST_Transform(c.geom, 4326))::json AS geometry,
               COALESCE(array_agg(DISTINCT p.category) FILTER (WHERE p.category IS NOT NULL), '{}') AS items,
               count(p.category)::int AS object_count,
               CASE WHEN %(target)s::text IS NULL THEN NULL ELSE (
                   SELECT round(ST_Distance(c.geom, ST_Transform(b.geom, 32636)))
                   FROM business_points b
                   WHERE b.snapshot_id = %(snapshot)s AND b.category = %(target)s
                   ORDER BY ST_Transform(b.geom, 32636) <-> c.geom LIMIT 1
               ) END AS nearest_target_m
        FROM cells c LEFT JOIN assigned p ON p.i = c.i AND p.j = c.j
        GROUP BY c.i, c.j, c.geom ORDER BY c.i, c.j
    """, params).fetchall()
    baskets = [r["items"] for r in rows]
    if city_baskets is not None:
        from geo import city_rules
        rules = mine_rules(city_rules.baskets_for(city_baskets, categories), support, confidence, lift, min_count)
        for rule in rules:   # the local check: cells of the study area where the whole rule is mapped
            items = set(rule["antecedent"]) | {rule["consequent"]}
            rule["area_count"] = sum(items <= set(b) for b in baskets)
        enough = bool(rows)                    # the rules come from the cities: any area with cells can use them
        rule_source = city_rules.source_info(city_baskets)
    else:
        enough = len(rows) >= MIN_CELLS
        rules = mine_rules(baskets, support, confidence, lift, min_count) if enough else []
        rule_source = {"kind": "local", "cell_count": len(rows)}
    if target:
        rules = [r for r in rules if r["consequent"] == target]
    counts = conn.execute(area_sql + """
        SELECT category, count(*)::int AS count FROM business_points b, area a
        WHERE b.snapshot_id = %(snapshot)s AND b.category = ANY(%(categories)s)
          AND ST_Covers(ST_Transform(a.geom, 4326), b.geom) GROUP BY category
    """, params).fetchall()
    return {"status": "ok" if enough else "insufficient_data", "rule_source": rule_source,
            "snapshot": snapshot, "cell_size_m": size, "grid_shift": shift,
            "cell_count": len(rows), "empty_cell_count": sum(not b for b in baskets),
            "minimum_cells": MIN_CELLS, "area_m2": bounds["area_m2"],
            "clipped_to_coverage": bounds["area_m2"] < valid["area_m2"] - 1,
            "category_counts": {key: next((r["count"] for r in counts if r["category"] == key), 0)
                                for key in categories},
            "parameters": {"min_support": support, "min_confidence": confidence,
                           "min_lift": lift, "min_count": min_count, "max_items": 3},
            "rules": rules, "cells": rows, "target": target,
            "candidates": candidate_cells(rows, rules, target) if target else []}
