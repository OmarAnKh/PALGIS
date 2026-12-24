"""Association rules learned from the BIG West Bank cities only, used for every study area.

Why: a village has too few mapped businesses to learn rules from (e.g. Beit Iba: 3 mapped pharmacies, so no rule
can reach 5 cells). So the rules come from the big cities and are only APPLIED to the study area.

Which cities ("training cities"):
  - PCBS 2026 projected population >= MIN_POPULATION (40,000),
  - in the West Bank (Gaza's OSM data may not show the destruction since October 2023),
  - with a real locality outline (not the approximate 2 km circle, which adds farmland and empty cells).
  In December 2026 that is Hebron, Nablus, Dura, Ramallah, Tulkarm, Jenin, Al-Bireh and Qalqiliya.

What is stored: one basket per mapped business inside those cities (all categories): its own categories and
the distance to the nearest point of every other category up to 1,000 m, in the `city_idw_baskets` table, one row
per business snapshot. Distances (not weights) are stored, so one build serves every radius (250 / 500 / 1,000 m).
Rules are mined from them on each request (fast, in Python), so the Associations page can still change the
categories and thresholds. Built once (scripts/build_city_rules.py, also run by scripts/load_businesses.py) or,
if missing, the first time they are needed.

Chance test (chosen 2026-12-24): with IDW weights, shuffled categories give about as many rules as the real data
at any global threshold (scripts/calibrate_associations.py, docs/association_calibration.csv). So at build time the
categories are shuffled SHUFFLES times among the businesses of each city (locations kept), and for every rule we
store its lift in the shuffles (mean and max). A rule is kept only if its real lift is above the max (beats all
20 shuffles, about p < 0.05); "times chance" = real lift / mean shuffled lift.
"""
import csv
import json
from pathlib import Path

from geo.business_categories import CATEGORIES

MIN_POPULATION = 40_000
POPULATION_YEAR = "2026"
DATA = Path(__file__).resolve().parent.parent / "pcbs_server" / "data"
SHUFFLES = 20
# the loosest thresholds the app accepts: the chance lifts are stored for every rule that can appear
CHANCE_SUPPORT, CHANCE_CONFIDENCE, CHANCE_MIN_COUNT = 0.005, 0.1, 2


def training_cities() -> list[dict]:
    """The localities whose mapped businesses teach the rules, with their outlines (see the module docstring)."""
    from geo import helpers, palestine
    with open(DATA / "population.csv", encoding="utf-8-sig") as f:
        population = {r["pcbs_code"]: float(r["population"] or 0) for r in csv.DictReader(f)
                      if r["year"] == POPULATION_YEAR}
    with open(DATA / "localities.csv", encoding="utf-8-sig") as f:
        localities = list(csv.DictReader(f))
    cities = []
    for row in localities:
        people = population.get(row["pcbs_code"], 0)
        if people < MIN_POPULATION:
            continue
        loc = {**row, "lat": float(row["lat"]), "lon": float(row["lon"])}
        if palestine.region_of(loc["lat"], loc["lon"]) != "WB":
            continue
        boundary = helpers.get_locality_boundary(loc)
        if boundary["approximate"]:
            continue
        cities.append({"pcbs_code": row["pcbs_code"], "name": row["name_ar"], "name_en": row["name_en"],
                       "population": int(people), "geometry": boundary["geometry"]})
    return sorted(cities, key=lambda c: -c["population"])


def build(snapshot_id: int) -> dict:
    """The baskets of every business in the training cities -> one stored row. A business inside two touching
    outlines (e.g. Ramallah and Al-Bireh) is kept once."""
    from geo import association, db
    cities = training_cities()
    anchors = {}
    params = {"snapshot": snapshot_id, "radius": association.MAX_RADIUS, "categories": list(CATEGORIES)}
    with db.separate_transaction() as conn:
        conn.execute("SET LOCAL statement_timeout = '120s'")
        for city in cities:
            area_sql = """WITH area AS (
                SELECT ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%(area)s), 4326), 32636) AS geom)"""
            for b in association.business_baskets(conn, area_sql, {**params, "area": json.dumps(city["geometry"])}):
                anchors.setdefault(b["id"], {"id": b["id"], "own": b["own"], "near": b["near"]})
        baskets = [anchors[k] for k in sorted(anchors)]
        chance = chance_lifts(conn, snapshot_id, cities, baskets)
    about = [{k: c[k] for k in ("pcbs_code", "name", "name_en", "population")} for c in cities]
    db.query("""
        INSERT INTO city_idw_baskets (snapshot_id, cities, baskets, chance)
        VALUES (%(s)s, %(cities)s, %(baskets)s, %(chance)s)
        ON CONFLICT (snapshot_id) DO UPDATE
        SET cities = EXCLUDED.cities, baskets = EXCLUDED.baskets, chance = EXCLUDED.chance, built_at = now()""",
             {"s": snapshot_id, "cities": json.dumps(about, ensure_ascii=False), "baskets": json.dumps(baskets),
              "chance": json.dumps(chance)})
    return {"cities": about, "baskets": baskets, "chance": chance}


def rule_key(rule: dict) -> str:
    """e.g. "banks+schools=>cafes"."""
    return "+".join(sorted(rule["antecedent"])) + "=>" + rule["consequent"]


def all_weights(baskets: list[dict], radius_m: int) -> list[dict]:
    from geo.association import basket_weights
    return [basket_weights(b["own"], b["near"], list(CATEGORIES), radius_m) for b in baskets]


def chance_lifts(conn, snapshot_id: int, cities: list[dict], baskets: list[dict]) -> dict:
    """{radius: {rule key: [mean shuffled lift, max shuffled lift]}} for every rule of the real baskets
    (a rule missing from a shuffle has lift 0 there)."""
    from geo.association import RADII, mine_rules
    real = {r: [rule_key(x) for x in mine_rules(all_weights(baskets, r), CHANCE_SUPPORT, CHANCE_CONFIDENCE, 0,
                                                CHANCE_MIN_COUNT)] for r in RADII}
    lifts = {r: {k: [] for k in real[r]} for r in RADII}
    load_points(conn, snapshot_id, cities)
    for _ in range(SHUFFLES):
        shuffled = shuffled_baskets(conn)
        for r in RADII:
            found = {rule_key(x): x["lift"] for x in mine_rules(all_weights(shuffled, r), 1e-9, 0, 0, 1)}
            for k in real[r]:
                lifts[r][k].append(found.get(k, 0.0))
    return {str(r): {k: [round(sum(v) / len(v), 4), round(max(v), 4)] for k, v in lifts[r].items()} for r in RADII}


def beats_chance(stored: dict, rules: list[dict], radius_m: int) -> list[dict]:
    """The rules whose lift beats all shuffles, each with chance_lift and times_chance (lift / chance lift)."""
    table = (stored.get("chance") or {}).get(str(radius_m), {})
    kept = []
    for rule in rules:
        mean_max = table.get(rule_key(rule))
        if mean_max and rule["lift"] > mean_max[1]:
            kept.append({**rule, "chance_lift": mean_max[0],
                         "times_chance": rule["lift"] / mean_max[0] if mean_max[0] else None})
    return kept


def load_points(conn, snapshot_id, cities):
    """Temp table pts: every business point within 1 km of a training city, with the city it belongs to."""
    conn.execute("DROP TABLE IF EXISTS pts")
    conn.execute("CREATE TEMP TABLE pts (id serial, city int, inside boolean, category text, geom geometry)")
    for i, city in enumerate(cities):
        conn.execute("""
            INSERT INTO pts (city, inside, category, geom)
            SELECT %(i)s, ST_Covers(c.g, ST_Transform(b.geom, 32636)), b.category, ST_Transform(b.geom, 32636)
            FROM business_points b,
                 (SELECT ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%(area)s), 4326), 32636) AS g) c
            WHERE b.snapshot_id = %(s)s AND ST_DWithin(ST_Transform(b.geom, 32636), c.g, 1000)
              AND NOT EXISTS (SELECT 1 FROM pts p WHERE p.geom = ST_Transform(b.geom, 32636)
                              AND p.category = b.category)""",
                     {"i": i, "area": json.dumps(city["geometry"]), "s": snapshot_id})
    # "inside" = inside ANY training city (a point near Ramallah may lie inside Al-Bireh)
    conn.execute("""UPDATE pts SET inside = ST_Covers(ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(%(all)s), 4326),
                    32636), geom)""", {"all": json.dumps({"type": "GeometryCollection",
                                                         "geometries": [c["geometry"] for c in cities]})})
    conn.execute("CREATE INDEX ON pts USING gist (geom)")
    conn.execute("ANALYZE pts")


def shuffled_baskets(conn):
    """Baskets ({own, near}) of the points inside the cities after shuffling categories within each city."""
    conn.execute("DROP TABLE IF EXISTS sh")
    conn.execute("""
        CREATE TEMP TABLE sh AS
        WITH a AS (SELECT id, city, inside, geom, row_number() OVER (PARTITION BY city ORDER BY random()) AS rn
                   FROM pts),
             b AS (SELECT city, category, row_number() OVER (PARTITION BY city ORDER BY id) AS rn FROM pts)
        SELECT a.id, a.inside, a.geom, b.category FROM a JOIN b USING (city, rn)""")
    conn.execute("CREATE INDEX ON sh USING gist (geom)")
    conn.execute("ANALYZE sh")
    rows = conn.execute("""
        SELECT a.id, a.category AS own, b.category, min(ST_Distance(a.geom, b.geom)) AS d
        FROM sh a LEFT JOIN sh b ON b.id <> a.id AND ST_DWithin(b.geom, a.geom, 1000)
        WHERE a.inside GROUP BY a.id, a.category, b.category""").fetchall()
    baskets = {}
    for r in rows:
        basket = baskets.setdefault(r["id"], {"own": [r["own"]], "near": {}})
        if r["category"]:
            basket["near"][r["category"]] = r["d"]
    return list(baskets.values())



def get(snapshot_id: int) -> dict:
    """The stored baskets of the training cities for this snapshot (built now if missing)."""
    from geo import db
    row = db.one("SELECT cities, baskets, chance FROM city_idw_baskets WHERE snapshot_id = %(s)s",
                 {"s": snapshot_id})
    return dict(row) if row else build(snapshot_id)


def baskets_for(stored: dict, categories: list[str], radius_m: int) -> list[dict]:
    """IDW baskets ({category: weight}) of ALL city businesses, with only the selected categories as items
    (the number of baskets stays the same, so the stored chance lifts fit any selection)."""
    from geo.association import basket_weights
    return [basket_weights(b["own"], b["near"], categories, radius_m) for b in stored["baskets"]]


def source_info(stored: dict, categories: list[str] | None = None) -> dict:
    """What the app, the model and the report say about where the rules come from."""
    return {"kind": "cities", "min_population": MIN_POPULATION, "population_year": POPULATION_YEAR,
            "cities": stored["cities"], "basket_count": len(stored["baskets"]), "shuffles": SHUFFLES}
