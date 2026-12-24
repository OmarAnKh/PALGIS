"""Import all association categories atomically from the existing Geofabrik extract.

    docker compose run --rm app python -m scripts.load_businesses [--force]

No new snapshot is visible until every category has been imported successfully.
The download time is recorded; it is NOT advertised as the OSM survey date.
"""
import json
import sys
from datetime import datetime, timezone

from geo import db, helpers, osm_extract, palestine
from geo.business_categories import CATEGORIES, CATALOG_VERSION


def load():
    palestine.ensure_loaded()
    print("Preparing the Geofabrik OSM extract (the first download can take several minutes)…", flush=True)
    path, _ = osm_extract.download(force="--force" in sys.argv)
    downloaded = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
    # All extraction must succeed before modifying the database. Concurrent loaders
    # cannot overwrite osmium's intermediate files (one loader per workspace).
    points = []
    for key, (_, _, tags) in CATEGORIES.items():
        raw = osm_extract.category_points(key, tags)
        # Clip before duplicate comparisons: the extract includes surrounding
        # countries and many parks that are outside the project's coverage.
        inside = db.query("""
            SELECT p.i::int AS i FROM unnest(%(lons)s::float8[], %(lats)s::float8[])
            WITH ORDINALITY AS p(lon, lat, i)
            WHERE EXISTS (SELECT 1 FROM regions r WHERE r.kind = 'region'
                          AND ST_Covers(r.geom, ST_SetSRID(ST_Point(p.lon, p.lat), 4326)))
            ORDER BY p.i
        """, {"lons": [p['lon'] for p in raw], "lats": [p['lat'] for p in raw]}) if raw else []
        clipped = [raw[r['i'] - 1] for r in inside]
        found = helpers.dedupe_facilities(clipped, max_m=30)
        points.extend({**point, "category": key} for point in found)
        print(f"{key}: {len(found)} objects ({len(raw) - len(clipped)} outside coverage; "
              f"{len(clipped) - len(found)} duplicates removed)", flush=True)
    with db.separate_transaction() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(714210)")
        row = conn.execute("""
            INSERT INTO business_snapshots (downloaded_at, source, catalog_version, categories, coverage)
            SELECT %s, %s, %s, %s, ST_Multi(ST_UnaryUnion(ST_Collect(geom)))
            FROM regions WHERE kind = 'region' RETURNING id
            """, (downloaded, osm_extract.URL, CATALOG_VERSION, list(CATEGORIES))).fetchone()
        snapshot_id = row["id"]
        sql = """
            INSERT INTO business_points (snapshot_id, osm_id, category, name, name_en, tags, geom)
            SELECT %(snapshot)s, %(osm_id)s, %(category)s, %(name)s, %(name_en)s,
                   %(tags)s::jsonb, ST_SetSRID(ST_Point(%(lon)s, %(lat)s), 4326)
            FROM business_snapshots s WHERE s.id = %(snapshot)s
              AND ST_Covers(s.coverage, ST_SetSRID(ST_Point(%(lon)s, %(lat)s), 4326))
            ON CONFLICT DO NOTHING
        """
        for start in range(0, len(points), 1000):
            conn.cursor().executemany(sql, [
                {**p, "snapshot": snapshot_id, "tags": json.dumps(p["tags"], ensure_ascii=False)}
                for p in points[start:start + 1000]])
        # Keep one complete snapshot. A failed transaction preserves the previous one.
        conn.execute("DELETE FROM business_snapshots WHERE id <> %s", (snapshot_id,))
        counts = conn.execute("SELECT category, count(*) AS n FROM business_points "
                              "WHERE snapshot_id = %s GROUP BY category ORDER BY category", (snapshot_id,)).fetchall()
    print(f"Snapshot {snapshot_id} committed; downloaded {downloaded.isoformat()}")
    for row in counts:
        print(f"  {row['category']}: {row['n']} mapped objects")
    print("Building the big-city IDW baskets (and shuffles) the association rules are learned from…", flush=True)
    from scripts import build_city_rules
    build_city_rules.main()


def main():
    # Exclusive creation works on Windows and Linux. Protect osmium's shared
    # intermediate filenames for the entire extraction, not just the DB commit.
    osm_extract.FOLDER.mkdir(parents=True, exist_ok=True)
    lock = osm_extract.FOLDER / "business-import.lock"
    try:
        handle = lock.open("x")
    except FileExistsError:
        sys.exit("Business import is already running. If it was interrupted, remove "
                 "cache/geofabrik/business-import.lock before retrying.")
    try:
        with handle:
            load()
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
