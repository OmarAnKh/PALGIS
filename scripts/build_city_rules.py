"""Build the stored grid cells of the big West Bank cities, from which the association rules are mined.

    docker compose run --rm app python -m scripts.build_city_rules

Run after scripts.load_businesses (which also runs it). Builds every cell size (250, 500, 1000 m) and grid shift
(0, half a cell) for the latest business snapshot. Without it the app builds a missing grid the first time it is
needed (a few seconds). See geo/city_rules.py for which cities are used and why.
"""
from geo import city_rules, db


def main():
    snapshot = db.one("SELECT id FROM business_snapshots ORDER BY id DESC LIMIT 1")
    if not snapshot:
        raise SystemExit("No business snapshot yet: run  python -m scripts.load_businesses  first.")
    for size in city_rules.SIZES:
        for shift in city_rules.SHIFTS:
            stored = city_rules.build(snapshot["id"], size, shift)
            info = city_rules.source_info(stored)
            print(f"{size} m, shift {shift}: {info['cell_count']} cells ({info['empty_cell_count']} empty)", flush=True)
    print("Training cities: " + ", ".join(f"{c['name_en']} ({c['population']:,})" for c in stored["cities"]))


if __name__ == "__main__":
    main()
