"""Save the OpenStreetMap facilities and roads of ALL of Palestine in PostGIS, from Geofabrik's daily extract.

    python -m scripts.load_osm                       (Docker: docker compose run --rm app python -m scripts.load_osm)
    python -m scripts.load_osm --force               download the extract again and save everything again
    python -m scripts.load_osm --buildings "نابلس"    also save the buildings of one governorate (before a demo)
    python -m scripts.load_osm --boundaries          also save every locality's outline from Nominatim (~15 min)
                                                     and then the outlines found in the extract (--outlines)
    python -m scripts.load_osm --outlines            outlines from the extract for localities that still have
                                                     only the approximate circle (matched by name; ~1 min)

Run it before a demo (and again after a week). Afterwards every facility and route question is answered from
PostGIS, also when OpenStreetMap cannot be reached (the tool log says from when the data are).

How (about 2 minutes + the routing network):
1. geo/osm_extract.py downloads ONE file, Geofabrik's "Israel and Palestine" extract (~120 MB, updated daily,
   checksum checked; kept in cache/geofabrik/ for 7 days), and cuts out our facilities, roads and buildings
   with osmium. Same OpenStreetMap tags as the Overpass questions the app asks.
   (We used to ask the public Overpass servers tile by tile: it took hours, and busy servers sometimes cut
   answers short, which lost about half of the schools.)
2. Each kind is saved as ONE download (so routing has one connected network), clipped to the West Bank and
   Gaza outlines (geo/palestine.py): no Israeli roads or facilities across the Green Line.
3. The road network for routing is built (geo/routing.py).

Buildings are big, so they are saved only for Ramallah & Al-Bireh (and --buildings <governorate>);
elsewhere the app downloads them when a question needs them.
"""
import csv
import json
import sys
import time
from pathlib import Path

import requests

from agent import built_data, osm_data
from geo import db, helpers, osm_extract, palestine, routing

ROOT = Path(__file__).resolve().parent.parent
OUTLINE_NEAR_M = 1000   # an outline must contain the PCBS point or be at most this far from it
OUTLINE_MATCH_MIN = 92  # its name must match the locality's name this well (0-100; 100 = same name)
OUTLINE_MAX_KM2 = 150   # bigger = a region or a council of many villages (as in geo/helpers.MAX_OUTLINE_KM2)
OUTLINES_CSV = ROOT / "cache" / "localities" / "outlines_matched.csv"
BUILT_MARGIN_M = 6000   # buildings around a governorate's localities (towns reach ~4.5 km from the PCBS centre)


def remove_older(kind: str, keep_key: str) -> None:
    """Delete smaller downloads of the same kind that the national one covers (keeps the database small)."""
    if kind in ("roads", "buildings"):
        db.query("""DELETE FROM feature_fetch f USING feature_fetch n
                    WHERE n.fetch_key = %(key)s AND f.kind = n.kind AND f.fetch_key <> n.fetch_key
                      AND ST_CoveredBy(f.bbox, n.bbox)""", {"key": keep_key})
    else:
        db.query("""DELETE FROM osm_fetch f USING osm_fetch n
                    WHERE n.fetch_key = %(key)s AND f.facility_type = n.facility_type AND f.fetch_key <> n.fetch_key
                      AND ST_CoveredBy(f.bbox, n.bbox)""", {"key": keep_key})


def load_facilities() -> None:
    box = palestine.PALESTINE_BOX
    for facility_type in osm_data.FACILITY_TYPES:
        saved = osm_data._saved(facility_type, box, osm_data.MAX_AGE_DAYS)
        if saved and "--force" not in sys.argv:
            print(f"  {facility_type}: already saved on {saved[1]} ({len(saved[0])} facilities) - skipped")
            continue
        count = osm_data.preload(facility_type, box, osm_extract.facilities(facility_type))
        remove_older(facility_type, osm_data._bbox_key(facility_type, box))
        print(f"  {facility_type}: {count} mapped facilities in Palestine saved")


def load_roads() -> None:
    box = palestine.PALESTINE_BOX
    saved = built_data.saved("roads", box, built_data.MAX_AGE_DAYS)
    if saved and "--force" not in sys.argv:
        print(f"  roads: already saved on {saved['day']} - skipped")
        key = saved["fetch_key"]
    else:
        print(f"  roads: {built_data.preload('roads', box, osm_extract.roads())} road lines in Palestine saved")
        key = built_data.saved("roads", box, None)["fetch_key"]
        remove_older("roads", key)
    if db.has_pgrouting() and not routing.network_ready(key):
        started = time.time()
        counts = routing.build_network(key)
        print(f"  routing network: {counts['edges']} road pieces, {counts['nodes']} junctions "
              f"({time.time() - started:.0f} s)")


def governorate_bbox(name: str | None) -> tuple:
    """Box around the localities of one governorate (Arabic or English name); None = Ramallah & Al-Bireh."""
    from pcbs_server.server import LOCALITIES, _match_governorate
    gov = _match_governorate(name) if name else "رام الله والبيرة"
    if gov is None:
        raise SystemExit(f"Unknown governorate: {name}")
    rows = LOCALITIES[LOCALITIES.governorate == gov]
    if name is None:                       # the pilot: only Ramallah and Al-Bireh themselves
        rows = rows[rows.pcbs_code.isin(["301810", "301790"])]
    centres = [[float(r.lon), float(r.lat)] for r in rows.itertuples()]
    return helpers.bbox({"type": "MultiPoint", "coordinates": centres}, margin_m=BUILT_MARGIN_M)


def load_buildings() -> None:
    name = sys.argv[sys.argv.index("--buildings") + 1] if "--buildings" in sys.argv else None
    bbox = governorate_bbox(name)
    saved = built_data.saved("buildings", bbox, built_data.MAX_AGE_DAYS)
    if saved and "--force" not in sys.argv:
        print(f"  buildings: already saved on {saved['day']} - skipped")
        return
    count = built_data.preload("buildings", bbox, osm_extract.buildings(bbox))
    remove_older("buildings", built_data.saved("buildings", bbox, None)["fetch_key"])
    print(f"  buildings ({name or 'Ramallah & Al-Bireh'}): {count} saved")


def load_boundaries() -> None:
    """Every locality's outline from Nominatim (1 request a second), saved in `boundaries`."""
    with open(ROOT / "pcbs_server" / "data" / "localities.csv", encoding="utf-8-sig") as f:
        localities = list(csv.DictReader(f))
    approximate = 0
    for i, loc in enumerate(localities, 1):
        b = helpers.get_locality_boundary(loc)
        approximate += b["approximate"]
        print(f"    boundaries: {i}/{len(localities)} ({approximate} approximate circles)", end="\r")
    print()


def load_outlines() -> None:
    """Outlines from the Geofabrik extract for the localities that have only the approximate 2 km circle
    (Nominatim had no outline for them). An outline is used only if it is near the PCBS point AND has the
    locality's name, and no other locality wants it: a wrong outline is worse than a labelled circle.
    Every match is written to cache/localities/outlines_matched.csv for a person to check."""
    from scripts.prepare_localities import is_camp, is_settlement, loose, score
    with open(ROOT / "pcbs_server" / "data" / "localities.csv", encoding="utf-8-sig") as f:
        localities = {r["pcbs_code"]: r for r in csv.DictReader(f)}
    # the circles, and the outlines this step set before (checked again, so the CSV lists all of them)
    circles = [r["locality_key"] for r in db.query(
        "SELECT locality_key FROM boundaries WHERE approximate OR source LIKE '%%Geofabrik%%'")]
    todo = [localities[c] for c in circles if c in localities]
    areas = [a for a in osm_extract.outlines() if not is_settlement(a["tags"])]
    # which outlines are near which locality points (one query; the outlines go in a temporary table)
    db.query("CREATE TEMP TABLE IF NOT EXISTS t_outlines (i int, geom geometry)")
    db.query("TRUNCATE t_outlines")
    for i, a in enumerate(areas):
        db.query("INSERT INTO t_outlines VALUES (%(i)s, ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%(g)s), 4326)))",
                 {"i": i, "g": json.dumps(a["geometry"])})
    near = db.query("""
        SELECT p.code, t.i, ST_Area(t.geom::geography) / 1e6 AS km2
        FROM unnest(%(codes)s::text[], %(lon)s::float8[], %(lat)s::float8[]) p(code, lon, lat)
        JOIN t_outlines t ON ST_DWithin(t.geom::geography, ST_SetSRID(ST_Point(p.lon, p.lat), 4326)::geography, %(m)s)
        WHERE ST_Area(t.geom::geography) <= %(max_m2)s""",
                    {"codes": [l["pcbs_code"] for l in todo], "lon": [float(l["lon"]) for l in todo],
                     "lat": [float(l["lat"]) for l in todo], "m": OUTLINE_NEAR_M, "max_m2": OUTLINE_MAX_KM2 * 1e6})
    # the loose form of every locality name -> its codes (to see if an outline is ANOTHER locality's)
    owners = {}
    for code, loc in localities.items():
        for name in (loc["name_ar"], loc["name_en"]):
            owners.setdefault(loose(name), set()).add(code)
    # the best-named outline for each locality
    best = {}
    for row in near:
        loc, area = localities[row["code"]], areas[row["i"]]
        forms = [loc["name_ar"], loc["name_en"], loc["name_en"].split("(")[0]] + loc["alt_names"].split("|")
        # only the outline's MAIN names: an alternative name can be a neighbour's («المجد» lists «سكة»)
        names = [area["tags"][k] for k in ("name", "name:ar", "name:en") if area["tags"].get(k)]
        if is_camp(*forms) != is_camp(*names):
            continue   # a camp never takes its town's outline («مخيم جنين» is not Jenin), nor a town a camp's
        if any(owners.get(loose(n), {row["code"]}) - {row["code"]} for n in names):
            continue   # the outline carries the name of another PCBS locality
        s = score([f.strip() for f in forms if f.strip()], names)
        if s >= OUTLINE_MATCH_MIN and (row["code"] not in best or (s, -row["km2"]) > best[row["code"]][:2]):
            best[row["code"]] = (s, -row["km2"], row["i"])
    # an outline wanted by two localities goes to neither (e.g. two villages with similar names)
    wanted = {}
    for code, (_, _, i) in best.items():
        wanted.setdefault(i, []).append(code)
    rows = []
    for code, (s, minus_km2, i) in sorted(best.items()):
        loc, area = localities[code], areas[i]
        shared = len(wanted[i]) > 1
        rows.append({"pcbs_code": code, "name_ar": loc["name_ar"], "name_en": loc["name_en"],
                     "osm_id": area["osm_id"], "osm_name": area["tags"].get("name", ""), "kind": area["kind"],
                     "name_score": round(s), "km2": round(-minus_km2, 2), "used": "no (shared)" if shared else "yes"})
        if not shared:
            helpers._save_boundary(code, loc["name_ar"], {
                "geometry": area["geometry"], "approximate": False,
                "source": f"OpenStreetMap ({area['osm_id']}, from the Geofabrik extract)"})
    OUTLINES_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTLINES_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["pcbs_code"])
        w.writeheader()
        w.writerows(rows)
    used = sum(r["used"] == "yes" for r in rows)
    print(f"  outlines: {used} of {len(todo)} circles replaced by a named OpenStreetMap outline "
          f"(check {OUTLINES_CSV.relative_to(ROOT)})")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    palestine.ensure_loaded()
    try:
        _, day = osm_extract.download(force="--force" in sys.argv)
    except requests.RequestException as e:
        sys.exit(f"Could not download the Geofabrik extract ({e}). Check the internet connection and run again.")
    print(f"OpenStreetMap extract from Geofabrik, downloaded {day}")
    print("Facilities (all of Palestine):")
    load_facilities()
    print("Roads (all of Palestine):")
    load_roads()
    print("Buildings:")
    load_buildings()
    if "--boundaries" in sys.argv:
        print("Locality outlines:")
        load_boundaries()
    if "--boundaries" in sys.argv or "--outlines" in sys.argv:
        load_outlines()
    # answers saved before this download were worked out with the older (or missing) data
    db.query("TRUNCATE answer_cache, step_cache")
    print("Saved answers and steps cleared (they used the older data).")
    print("Done: facility and route questions in all of Palestine now work even when OpenStreetMap is unreachable.")


if __name__ == "__main__":
    main()
