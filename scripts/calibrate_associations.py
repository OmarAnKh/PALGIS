"""Pick the association-rule thresholds: real big-city rules against rules from SHUFFLED categories.

    docker compose run --rm app python -m scripts.calibrate_associations [--shuffles 20]

Why: with IDW weights, lift is above 1 even for unrelated categories (min(a, b) >= a*b), and dense centres repeat
the same evidence in many baskets. So we keep every business where it is, shuffle the categories among the
businesses of each city (this breaks any real "what is near what"), and mine rules again. Good thresholds give many
real rules and almost no shuffled ones. Writes docs/association_calibration.csv (one row per radius and thresholds).
"""
import argparse
import csv
import json
import statistics
from pathlib import Path

from geo import association, city_rules, db
from geo.business_categories import CATEGORIES

OUT = Path(__file__).resolve().parent.parent / "docs" / "association_calibration.csv"
SUPPORTS = (0.01, 0.02, 0.03, 0.05)
CONFIDENCES = (0.3, 0.4, 0.5, 0.6, 0.7)
LIFTS = (1.1, 1.5, 2.0, 3.0)
BUSINESSES = ("cafes", "restaurants", "hairdressers", "supermarkets", "convenience", "bakeries", "banks",
              "clothes", "pharmacies")


def rules_at(stored_baskets, radius):
    """All rules at the lowest thresholds (filtered later: support, confidence, lift, count are fixed per rule)."""
    weights = [association.basket_weights(b["own"], b["near"], list(CATEGORIES), radius) for b in stored_baskets]
    return association.mine_rules(weights, min(SUPPORTS), min(CONFIDENCES), 1.0, association.DEFAULT_MIN_COUNT)


def kept(rules, support, confidence, lift):
    return [r for r in rules if r["support"] + 1e-12 >= support and r["confidence"] + 1e-12 >= confidence
            and r["lift"] + 1e-12 >= lift]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shuffles", type=int, default=20)
    args = parser.parse_args()
    snapshot = db.one("SELECT id FROM business_snapshots ORDER BY id DESC LIMIT 1")["id"]
    stored = city_rules.get(snapshot)
    cities = city_rules.training_cities()
    real = {r: rules_at(stored["baskets"], r) for r in association.RADII}
    fake = {r: [] for r in association.RADII}
    with db.separate_transaction() as conn:
        conn.execute("SET LOCAL statement_timeout = '600s'")
        city_rules.load_points(conn, snapshot, cities)
        for i in range(args.shuffles):
            baskets = city_rules.shuffled_baskets(conn)
            for r in association.RADII:
                fake[r].append(rules_at(baskets, r))
            print(f"shuffle {i + 1}/{args.shuffles}", flush=True)
    rows = []
    for r in association.RADII:
        for s in SUPPORTS:
            for c in CONFIDENCES:
                for lift in LIFTS:
                    real_rules = kept(real[r], s, c, lift)
                    fake_counts = [len(kept(f, s, c, lift)) for f in fake[r]]
                    rows.append({"radius_m": r, "min_support": s, "min_confidence": c, "min_lift": lift,
                                 "real_rules": len(real_rules),
                                 "businesses_with_rules": sum(any(x["consequent"] == b for x in real_rules)
                                                              for b in BUSINESSES),
                                 "shuffled_mean": round(statistics.mean(fake_counts), 2),
                                 "shuffled_max": max(fake_counts)})
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {OUT} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
