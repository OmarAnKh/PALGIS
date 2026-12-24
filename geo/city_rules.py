"""Association rules learned from the BIG West Bank cities only, used for every study area.

Why: a village has too few mapped businesses to learn rules from (e.g. Beit Iba: 3 mapped pharmacies, so no rule
can reach 5 cells). So the rules come from the big cities and are only APPLIED to the study area.

Which cities ("training cities"):
  - PCBS 2026 projected population >= MIN_POPULATION (40,000),
  - in the West Bank (Gaza's OSM data may not show the destruction since October 2023),
  - with a real locality outline (not the approximate 2 km circle, which adds farmland and empty cells).
  In December 2026 that is Hebron, Nablus, Dura, Ramallah, Tulkarm, Jenin, Al-Bireh and Qalqiliya.

What is stored: the grid cells (baskets) of those cities, one row per business snapshot, cell size and grid shift,
in the `city_baskets` table. Rules are mined from the stored baskets on each request (fast, in Python), so the
Associations page can still change the categories and thresholds. Baskets are built once (scripts/build_city_rules.py,
also run by scripts/load_businesses.py) or, if missing, the first time they are needed.
"""
import csv
import json
from pathlib import Path

from geo.business_categories import CATEGORIES

MIN_POPULATION = 40_000
POPULATION_YEAR = "2026"
DATA = Path(__file__).resolve().parent.parent / "pcbs_server" / "data"
SIZES = (250, 500, 1000)
SHIFTS = (0, 0.5)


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


def build(snapshot_id: int, cell_size_m: int, grid_shift: float) -> dict:
    """Grid cells of every training city -> one stored row. A cell shared by two touching cities (e.g. Ramallah
    and Al-Bireh) is kept once, with the categories found in either."""
    from geo import association, db
    cities = training_cities()
    cells = {}
    for city in cities:
        result = association.analyze(city["geometry"], list(CATEGORIES), cell_size_m, grid_shift=grid_shift,
                                     rule_source="local")
        for cell in result.get("cells") or []:
            cells.setdefault(cell["id"], set()).update(cell["items"])
    baskets = [sorted(items) for _, items in sorted(cells.items())]
    about = [{k: c[k] for k in ("pcbs_code", "name", "name_en", "population")} for c in cities]
    db.query("""
        INSERT INTO city_baskets (snapshot_id, cell_size_m, grid_shift, cities, baskets)
        VALUES (%(s)s, %(size)s, %(shift)s, %(cities)s, %(baskets)s)
        ON CONFLICT (snapshot_id, cell_size_m, grid_shift) DO UPDATE
        SET cities = EXCLUDED.cities, baskets = EXCLUDED.baskets, built_at = now()""",
             {"s": snapshot_id, "size": cell_size_m, "shift": grid_shift,
              "cities": json.dumps(about, ensure_ascii=False), "baskets": json.dumps(baskets)})
    return {"cities": about, "baskets": baskets}


def get(snapshot_id: int, cell_size_m: int, grid_shift: float) -> dict:
    """The stored baskets of the training cities for this snapshot and grid (built now if missing)."""
    from geo import db
    row = db.one("""SELECT cities, baskets FROM city_baskets
                    WHERE snapshot_id = %(s)s AND cell_size_m = %(size)s AND grid_shift = %(shift)s""",
                 {"s": snapshot_id, "size": cell_size_m, "shift": grid_shift})
    return dict(row) if row else build(snapshot_id, cell_size_m, grid_shift)


def baskets_for(stored: dict, categories: list[str]) -> list[list[str]]:
    """The stored baskets limited to the selected categories (empty cells stay: they are observations too)."""
    wanted = set(categories)
    return [[item for item in basket if item in wanted] for basket in stored["baskets"]]


def source_info(stored: dict) -> dict:
    """What the app, the model and the report say about where the rules come from."""
    return {"kind": "cities", "min_population": MIN_POPULATION, "population_year": POPULATION_YEAR,
            "cities": stored["cities"], "cell_count": len(stored["baskets"]),
            "empty_cell_count": sum(not b for b in stored["baskets"])}
