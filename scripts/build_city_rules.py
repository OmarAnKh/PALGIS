"""Build the stored grid cells of the big West Bank cities, from which the association rules are mined.

    docker compose run --rm app python -m scripts.build_city_rules

Run after scripts.load_businesses (which also runs it). Stores one IDW basket per business of the big cities
(distances up to 1,000 m, so all radii) for the latest business snapshot. Without it the app builds them the
first time they are needed (a few seconds). See geo/city_rules.py for which cities are used and why.
"""
from geo import city_rules, db


def main():
    snapshot = db.one("SELECT id FROM business_snapshots ORDER BY id DESC LIMIT 1")
    if not snapshot:
        raise SystemExit("No business snapshot yet: run  python -m scripts.load_businesses  first.")
    stored = city_rules.build(snapshot["id"])
    print(f"{len(stored['baskets'])} business baskets", flush=True)
    print("Training cities: " + ", ".join(f"{c['name_en']} ({c['population']:,})" for c in stored["cities"]))


if __name__ == "__main__":
    main()
