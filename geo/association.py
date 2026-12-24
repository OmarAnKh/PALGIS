"""Spatial association rules from IDW point baskets (PostGIS distances; small, auditable Apriori in Python).

Since 2026-12-24 there is no grid. Every mapped business is ONE basket (one per OSM object):
  - its own category (or categories) with weight 1,
  - every other category with a mapped point within the radius (250, 500 or 1,000 m), weighted by the
    distance to its NEAREST point: inverse distance weighting (IDW, power 1)
        weight = min(1, 50 / d)      50 m or closer = 1,  100 m = 0.5,  250 m = 0.2,  500 m = 0.1
  - categories farther than the radius are not in the basket (weight 0).
Neighbours are taken from the whole snapshot, also outside the study area, so edge points keep their neighbours.

Weighted Apriori: an itemset's weight in a basket = the SMALLEST weight of its members (0 if one is missing);
weighted support = sum of those weights / number of baskets; confidence = support(X + Y) / support(X);
lift = confidence / support(Y). `count` = how many baskets hold the whole itemset (any weight): min_count and
the evidence labels use it. Note: with weights, lift is above 1 even for unrelated categories (min(a, b) >= a*b),
so city rules must also beat the same rule in 20 shuffles of the categories (geo/city_rules.beats_chance);
`times_chance` = lift / the mean shuffled lift.

Where the rules come from (rule_source):
  "cities" (the app's default): rules are mined from the stored baskets of the big West Bank cities
           (geo/city_rules.py) and only APPLIED to the study area, so small places are not too small for rules.
  "local":  rules are mined from the study area's own businesses (the holdout audit only).

Candidate places for a new business (with a target): sample points every 100 m across the study area (wider when
the area is large). A point is a candidate when a rule for the target matches it (all antecedent categories
within the radius) and no target business is mapped within 100 m of it.
Rules describe mapped co-occurrence, not causation or business profitability.
"""
import json
import math
from itertools import combinations

from geo.business_categories import CATEGORIES, CATALOG_VERSION

RADII = (250, 500, 1000)
MAX_RADIUS = max(RADII)
NEAR_FULL_M = 50          # a neighbour this close (or closer) has weight 1
SAMPLE_SPACING_M = 100    # candidate sample points, metres apart
MAX_SAMPLES = 4000        # larger areas get a wider spacing (said in the result)
CANDIDATE_CLEAR_M = 100   # a sample point with the target mapped this close already "has" it
MIN_BASKETS = 20          # local rules need at least this many businesses
VIEW_CANDIDATES = 500     # the browser gets the strongest candidates only (the count says how many there are)
MAX_AREA_M2 = 250_000_000
# Defaults chosen 2026-12-24 with the chance test (geo/city_rules.py): weighted confidences are low (30-70 %), and
# a global lift threshold proves little with IDW weights, so the per-rule chance test does the filtering.
DEFAULT_SUPPORT = 0.01
DEFAULT_CONFIDENCE = 0.3
DEFAULT_LIFT = 1.0
DEFAULT_MIN_COUNT = 5


def idw_weight(distance_m, radius_m=500):
    """IDW weight of a neighbour: min(1, 50 / d) inside the radius, 0 beyond it."""
    if distance_m is None or distance_m > radius_m:
        return 0.0
    return 1.0 if distance_m <= NEAR_FULL_M else NEAR_FULL_M / distance_m


def basket_weights(own, near, categories, radius_m):
    """{category: weight} of one basket. own = the point's own categories (weight 1),
    near = {category: distance (m) to its nearest other point}."""
    weights = {}
    for category in categories:
        if category in own:
            weights[category] = 1.0
        else:
            w = idw_weight(near.get(category), radius_m)
            if w > 0:
                weights[category] = w
    return weights


def mine_rules(baskets, min_support=DEFAULT_SUPPORT, min_confidence=DEFAULT_CONFIDENCE, min_lift=DEFAULT_LIFT,
               min_count=DEFAULT_MIN_COUNT, max_items=3):
    """Weighted Apriori with single-category consequents. baskets = [{category: weight 0..1}, ...]."""
    n = len(baskets)
    if not n:
        return []
    holders = {}                                  # category -> indices of the baskets that have it
    for i, basket in enumerate(baskets):
        for item in basket:
            holders.setdefault(item, set()).add(i)
    stats = {}                                    # itemset -> (weight sum, basket count)
    previous = set()
    for size in range(1, max_items + 1):
        frequent = set()
        for candidate in combinations(sorted(holders), size):
            itemset = frozenset(candidate)
            if size > 1 and any(frozenset(s) not in previous for s in combinations(candidate, size - 1)):
                continue
            having = set.intersection(*(holders[item] for item in candidate))
            weight = sum(min(baskets[i][item] for item in candidate) for i in having)
            if len(having) >= min_count and weight / n + 1e-12 >= min_support:
                stats[itemset] = (weight, len(having))
                frequent.add(itemset)
        previous = frequent
        if not previous:
            break
    rules = []
    for items, (joint, count) in stats.items():
        if len(items) < 2:
            continue
        for target in sorted(items):
            antecedent = items - {target}
            (a, a_count), (b, b_count) = stats[antecedent], stats[frozenset({target})]
            support, confidence = joint / n, joint / a
            lift = confidence / (b / n)
            if confidence + 1e-12 < min_confidence or lift + 1e-12 < min_lift:
                continue
            rules.append({"antecedent": sorted(antecedent), "consequent": target,
                          "count": count, "antecedent_count": a_count, "consequent_count": b_count,
                          "support": support, "confidence": confidence, "lift": lift,
                          "leverage": support - (a / n) * (b / n)})
    return sorted(rules, key=lambda r: (-r["lift"], -r["count"], r["antecedent"], r["consequent"]))


def candidate_points(samples, rules, target):
    """Sample points that match at least one rule for the target and have no target within 100 m.
    strength of a rule at a point = its confidence x the antecedent's weight there (smallest member weight)."""
    target_rules = [(i, r) for i, r in enumerate(rules) if r["consequent"] == target]
    result = []
    for point in samples:
        nearest = point["near"].get(target)
        if nearest is not None and nearest <= CANDIDATE_CLEAR_M:
            continue
        matches = []
        for i, rule in target_rules:
            if all(item in point["weights"] for item in rule["antecedent"]):
                weight = min(point["weights"][item] for item in rule["antecedent"])
                matches.append({"rule_index": i, "antecedent_weight": round(weight, 4),
                                "strength": rule["confidence"] * weight})
        if matches:
            result.append({"id": point["id"], "lat": point["lat"], "lon": point["lon"], "x": point["x"],
                           "y": point["y"], "nearest_target_m": nearest, "matches": matches})
    return result


def target_nearby(basket, target):
    """Holdout truth: the target is the point's own category or mapped within 100 m."""
    return target in basket["own"] or (basket["near"].get(target, math.inf) <= CANDIDATE_CLEAR_M)


def evaluate_holdout(baskets, target, radius_m=500, min_support=DEFAULT_SUPPORT,
                     min_confidence=DEFAULT_CONFIDENCE, min_lift=DEFAULT_LIFT, min_count=DEFAULT_MIN_COUNT):
    """Exploratory west/east holdout: rules from the western 70 % of the businesses, tested on the east, with a
    gap of two radii so test baskets do not see training points. The target itself is left out of the test
    baskets' items. The baseline ranks by OTHER category richness. Mapped occurrence only, not profit."""
    if len(baskets) < 30:
        return {"status": "insufficient_data"}
    xs = sorted(b["x"] for b in baskets)
    split = xs[int(len(xs) * .7)]
    train = [b for b in baskets if b["x"] < split - radius_m]
    test = [b for b in baskets if b["x"] >= split + radius_m]
    if len(train) < MIN_BASKETS or len(test) < 10:
        return {"status": "insufficient_data", "train_baskets": len(train), "test_baskets": len(test)}
    rules = [r for r in mine_rules([b["weights"] for b in train], min_support, min_confidence, min_lift,
                                   min_count) if r["consequent"] == target]
    positives = sum(target_nearby(b, target) for b in test)
    if not positives:
        return {"status": "insufficient_data", "reason": "No mapped target in the holdout",
                "train_baskets": len(train), "test_baskets": len(test)}
    others = [{**b, "items": {k for k in b["weights"] if k != target}} for b in test]
    predicted = [b for b in others if any(set(r["antecedent"]) <= b["items"] for r in rules)]
    hits = sum(target_nearby(b, target) for b in predicted)
    baseline = sorted(others, key=lambda b: (-len(b["items"]), b["id"]))[:len(predicted)]
    baseline_hits = sum(target_nearby(b, target) for b in baseline)
    return {"status": "ok", "train_baskets": len(train), "test_baskets": len(test),
            "excluded_baskets": len(baskets) - len(train) - len(test), "rule_count": len(rules),
            "test_target_baskets": positives, "predicted_baskets": len(predicted),
            "precision": hits / len(predicted) if predicted else None, "recall": hits / positives,
            "baseline": "other-category richness at the same number of predicted baskets",
            "baseline_precision": baseline_hits / len(baseline) if baseline else None,
            "baseline_recall": baseline_hits / positives}


# ------------------------------------------------------------------ PostGIS: distances to neighbours
NEAR_SQL = """
    SELECT a.id, b.category, min(ST_Distance(a.geom, ST_Transform(b.geom, 32636))) AS d
    FROM anchors a JOIN business_points b
      ON b.snapshot_id = %(snapshot)s AND b.category = ANY(%(categories)s)
     AND ST_DWithin(ST_Transform(b.geom, 32636), a.geom, %(radius)s)    -- uses business_points_metric_idx
     AND b.osm_id IS DISTINCT FROM a.osm_id                             -- not the point itself
    GROUP BY a.id, b.category"""

# CTE `anchors (id, osm_id, own, geom)`: one row per mapped business (OSM object) inside `area`
BUSINESS_ANCHORS = """
    anchors AS MATERIALIZED (
        SELECT b.osm_id AS id, b.osm_id, array_agg(DISTINCT b.category) AS own,
               ST_Transform((array_agg(b.geom))[1], 32636) AS geom
        FROM business_points b, area a
        WHERE b.snapshot_id = %(snapshot)s AND b.category = ANY(%(categories)s)
          AND ST_Covers(ST_Transform(a.geom, 4326), b.geom)
        GROUP BY b.osm_id
    )"""


def near_distances(conn, with_sql, params):
    """{anchor id: {category: distance to its nearest other point (m)}} for the anchors of `with_sql`
    (a "WITH ... anchors AS (...)" prefix)."""
    near = {}
    for row in conn.execute(with_sql + NEAR_SQL, params).fetchall():
        near.setdefault(row["id"], {})[row["category"]] = round(row["d"], 1)
    return near


def business_baskets(conn, with_area_sql, params):
    """The mapped businesses inside the area as baskets: id, lat, lon, x, y (UTM), own categories, near."""
    with_sql = with_area_sql + "," + BUSINESS_ANCHORS
    rows = conn.execute(with_sql + """
        SELECT id, own, ST_X(geom) AS x, ST_Y(geom) AS y,
               ST_Y(ST_Transform(geom, 4326)) AS lat, ST_X(ST_Transform(geom, 4326)) AS lon
        FROM anchors ORDER BY id""", params).fetchall()
    near = near_distances(conn, with_sql, params)
    return [{"id": r["id"], "own": sorted(r["own"]), "near": near.get(r["id"], {}),
             "lat": round(r["lat"], 6), "lon": round(r["lon"], 6), "x": r["x"], "y": r["y"]} for r in rows]


def sample_points(conn, with_area_sql, params, spacing_m):
    """Regular sample points (centres of a spacing_m grid, inside the area) with their neighbour distances."""
    with_sql = with_area_sql + """,
        samples AS (
            SELECT g.i, g.j, ST_Centroid(g.geom) AS geom
            FROM area a CROSS JOIN LATERAL ST_SquareGrid(%(spacing)s, a.geom) g
            WHERE ST_Covers(a.geom, ST_Centroid(g.geom))
        ), anchors AS MATERIALIZED (
            SELECT i::text || ':' || j::text AS id, NULL::text AS osm_id, geom FROM samples
        )"""
    params = {**params, "spacing": spacing_m}
    rows = conn.execute(with_sql + """
        SELECT id, ST_X(geom) AS x, ST_Y(geom) AS y,
               ST_Y(ST_Transform(geom, 4326)) AS lat, ST_X(ST_Transform(geom, 4326)) AS lon
        FROM anchors ORDER BY id""", params).fetchall()
    near = near_distances(conn, with_sql, params)
    return [{"id": r["id"], "near": near.get(r["id"], {}), "lat": round(r["lat"], 6), "lon": round(r["lon"], 6),
             "x": r["x"], "y": r["y"]} for r in rows]


def spacing_for(area_m2):
    """100 m, or wider (in steps of 10 m) so that the area has at most MAX_SAMPLES sample points."""
    if area_m2 / SAMPLE_SPACING_M ** 2 <= MAX_SAMPLES:
        return SAMPLE_SPACING_M
    return int(math.ceil(math.sqrt(area_m2 / MAX_SAMPLES) / 10) * 10)


# ------------------------------------------------------------------ the analysis
def analyze(geometry, categories, radius_m=500, min_support=DEFAULT_SUPPORT, min_confidence=DEFAULT_CONFIDENCE,
            min_lift=DEFAULT_LIFT, min_count=DEFAULT_MIN_COUNT, target=None, rule_source="cities"):
    """One consistent DB snapshot for metadata, baskets, rules and candidate points."""
    from geo import db
    if len(set(categories)) != len(categories) or not 2 <= len(categories) <= len(CATEGORIES):
        raise ValueError("Select at least two different categories / اختر فئتين مختلفتين على الأقل")
    if set(categories) - CATEGORIES.keys() or (target and target not in categories):
        raise ValueError("Unknown category or target not selected / فئة غير معروفة أو الهدف غير محدد")
    if radius_m not in RADII:
        raise ValueError("Invalid radius / نصف قطر غير صالح")
    if (not 0 < min_support <= 1 or not 0 <= min_confidence <= 1
            or not 0 <= min_lift <= 100 or not 2 <= min_count <= 100_000):
        raise ValueError("Invalid rule thresholds / حدود قواعد غير صالحة")
    if rule_source not in ("cities", "local"):
        raise ValueError("Unknown rule source / مصدر قواعد غير معروف")
    db.one("SELECT 1")  # initialize schema before opening the read-only transaction
    city_baskets = None
    if rule_source == "cities":
        from geo import city_rules
        snapshot = db.one("SELECT id FROM business_snapshots ORDER BY id DESC LIMIT 1")
        if snapshot:   # built here, OUTSIDE the read-only transaction below (it writes the stored baskets)
            city_baskets = city_rules.get(snapshot["id"])
    with db.separate_transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '45s'")
        return _analyze(conn, geometry, categories, radius_m, min_support, min_confidence, min_lift, min_count,
                        target, city_baskets)


def _analyze(conn, geometry, categories, radius, support, confidence, lift, min_count, target, city_baskets=None):
    """city_baskets = the stored big-city baskets (geo/city_rules.get) to mine the rules from; None = the
    study area's own businesses."""
    snapshot = conn.execute("""
        SELECT id, downloaded_at::text, imported_at::text, categories, source, catalog_version
        FROM business_snapshots ORDER BY id DESC LIMIT 1
    """).fetchone()
    if (not snapshot or snapshot["catalog_version"] != CATALOG_VERSION
            or not set(categories) <= set(snapshot["categories"])):
        return {"status": "data_required", "load_command":
                "docker compose run --rm app python -m scripts.load_businesses"}
    params = {"area": json.dumps(geometry), "snapshot": snapshot["id"], "radius": radius,
              "categories": categories}
    area_sql = """
        WITH requested AS (
            SELECT ST_SetSRID(ST_GeomFromGeoJSON(%(area)s), 4326) AS geom
        ), area AS (
            SELECT ST_SnapToGrid(ST_Transform(ST_CollectionExtract(
                   ST_Intersection(r.geom, s.coverage), 3), 32636), 0.001) AS geom
            FROM requested r, business_snapshots s WHERE s.id = %(snapshot)s
        )"""
    valid = conn.execute("""SELECT ST_IsValid(g) AS valid,
        ST_GeometryType(g) AS kind, ST_Area(ST_Transform(g, 32636)) AS area_m2
        FROM (SELECT ST_SetSRID(ST_GeomFromGeoJSON(%(area)s), 4326) AS g) q""", params).fetchone()
    if not valid["valid"] or valid["kind"] not in ("ST_Polygon", "ST_MultiPolygon"):
        raise ValueError("A valid polygon is required / يلزم مضلع صالح")
    if valid["area_m2"] > MAX_AREA_M2:
        raise ValueError("Select an area smaller than 250 km² / اختر منطقة أصغر من 250 كم²")
    bounds = conn.execute(area_sql + " SELECT ST_IsEmpty(geom) AS empty, ST_Area(geom) AS area_m2 FROM area",
                          params).fetchone()
    if bounds["empty"]:
        raise ValueError("Study area is outside snapshot coverage / المنطقة خارج تغطية البيانات")

    points = business_baskets(conn, area_sql, params)
    for p in points:
        p["weights"] = basket_weights(p["own"], p["near"], categories, radius)
    if city_baskets is not None:
        from geo import city_rules
        mined = mine_rules(city_rules.baskets_for(city_baskets, categories, radius), support, confidence, lift,
                           min_count)
        rules = city_rules.beats_chance(city_baskets, mined, radius)   # drop rules that shuffled data also gives
        rules.sort(key=lambda r: (-(r["times_chance"] or 0), -r["count"], r["antecedent"], r["consequent"]))
        enough = True                          # the rules come from the cities: any area can use them
        rule_source = {**city_rules.source_info(city_baskets, categories), "rules_before_chance_test": len(mined)}
    else:
        enough = len(points) >= MIN_BASKETS
        rules = mine_rules([p["weights"] for p in points], support, confidence, lift, min_count) if enough else []
        rule_source = {"kind": "local", "basket_count": len(points)}
    if target:
        rules = [r for r in rules if r["consequent"] == target]
    for rule in rules:   # the local check: businesses of the study area that have the whole rule in range
        items = set(rule["antecedent"]) | {rule["consequent"]}
        rule["area_count"] = sum(items <= p["weights"].keys() for p in points)

    candidates, spacing = [], None
    if target and rules:
        spacing = spacing_for(bounds["area_m2"])
        samples = sample_points(conn, area_sql, params, spacing)
        for s in samples:
            s["weights"] = basket_weights((), s["near"], categories, radius)
        candidates = candidate_points(samples, rules, target)
    counts = {}
    for p in points:
        for category in p["own"]:
            counts[category] = counts.get(category, 0) + 1
    return {"status": "ok" if enough else "insufficient_data", "rule_source": rule_source,
            "snapshot": snapshot, "radius_m": radius, "basket_count": len(points),
            "minimum_baskets": MIN_BASKETS, "area_m2": bounds["area_m2"],
            "clipped_to_coverage": bounds["area_m2"] < valid["area_m2"] - 1,
            "category_counts": {key: counts.get(key, 0) for key in categories},
            "parameters": {"min_support": support, "min_confidence": confidence,
                           "min_lift": lift, "min_count": min_count, "max_items": 3},
            "rules": rules, "points": points, "target": target,
            "sample_spacing_m": spacing, "candidates": candidates}


def for_view(result):
    """The result for the browser (Associations page, map): points and candidates without distances or metric
    coordinates; each candidate keeps only its strongest rule. Thousands of points stay small."""
    if result.get("status") != "ok":
        return result
    points = [{"id": p["id"], "lat": round(p["lat"], 5), "lon": round(p["lon"], 5), "own": p["own"],
               "weights": {k: round(v, 2) for k, v in p["weights"].items()}} for p in result["points"]]
    candidates = []
    for c in result["candidates"]:
        best = max(c["matches"], key=lambda m: m["strength"])
        candidates.append({"lat": round(c["lat"], 5), "lon": round(c["lon"], 5), "rule_index": best["rule_index"],
                           "strength": round(best["strength"], 3)})
    candidates.sort(key=lambda c: -c["strength"])
    return {**result, "points": points, "candidates": candidates[:VIEW_CANDIDATES],
            "candidate_count": len(candidates)}
