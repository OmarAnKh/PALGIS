"""Download the OpenStreetMap facilities, buildings and roads of the whole pilot area once and save them in PostGIS.

    python -m scripts.load_osm          (Docker: docker compose run --rm app python -m scripts.load_osm)
    python -m scripts.load_osm --force  download again even the types saved less than 7 days ago

Run it before a demo (and again after a week), while the public Overpass servers work. Afterwards
every facility question in the pilot area is answered from PostGIS, and if OpenStreetMap cannot
be reached later, these saved facilities are still used (the tool log says from when).

The area: all localities in pcbs_server/data/localities.csv plus MARGIN_M around their centres
(the "nearest facility" search looks up to 8 km from a clicked point).
"""
import csv
import sys
from pathlib import Path

import requests

from agent import built_data, osm_data
from geo import helpers

ROOT = Path(__file__).resolve().parent.parent
MARGIN_M = 12000
BUILT_MARGIN_M = 6000   # buildings/roads are only measured INSIDE a study area; 6 km covers the real
                        # Ramallah and Al-Bireh boundaries (they reach ~4.5 km from the PCBS centre)


def pilot_bbox(margin_m: float = MARGIN_M) -> tuple:
    """(min_lat, min_lon, max_lat, max_lon) around all pilot localities, grown by margin_m (PostGIS)."""
    with open(ROOT / "pcbs_server" / "data" / "localities.csv", encoding="utf-8-sig") as f:
        centres = [[float(row["lon"]), float(row["lat"])] for row in csv.DictReader(f)]
    return helpers.bbox({"type": "MultiPoint", "coordinates": centres}, margin_m=margin_m)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    bbox = pilot_bbox()
    print(f"Pilot area: {', '.join(f'{v:.4f}' for v in bbox)} (min_lat, min_lon, max_lat, max_lon)")
    failed = []
    for facility_type in osm_data.FACILITY_TYPES:
        saved = osm_data._saved(facility_type, bbox, osm_data.MAX_AGE_DAYS)
        if saved and "--force" not in sys.argv:
            print(f"  {facility_type}: already saved on {saved[1]} ({len(saved[0])} facilities) - skipped")
            continue
        try:
            count = osm_data.preload(facility_type, bbox)
            print(f"  {facility_type}: {count} mapped facilities saved")
        except requests.RequestException as e:
            print(f"  {facility_type}: FAILED - {e}")
            failed.append(facility_type)
    built_bbox = pilot_bbox(BUILT_MARGIN_M)
    for kind in built_data.KINDS:
        saved = built_data.saved(kind, built_bbox, built_data.MAX_AGE_DAYS)
        if saved and "--force" not in sys.argv:
            print(f"  {kind}: already saved on {saved['day']} - skipped")
            continue
        try:
            print(f"  {kind}: {built_data.preload(kind, built_bbox)} mapped {kind} saved")
        except requests.RequestException as e:
            print(f"  {kind}: FAILED - {e}")
            failed.append(kind)
    if failed:
        print("Some downloads failed (the public Overpass servers are busy). Run the script again later.")
        sys.exit(1)
    print("Done: facility questions in the pilot area now work even when OpenStreetMap is unreachable.")


if __name__ == "__main__":
    main()
