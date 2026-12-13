"""Load the GeoMOLG "approved urban master plans" GeoPackage into PostGIS as an OFFLINE FALLBACK.

The live GeoMOLG service (arcgis_server/geomolg.py) closes to the public in the mornings. This loads a
local copy of the master-plan land-use layer into the `master_plan` table so the app can still answer
master-plan questions when the live service is unavailable (arcgis_server/fallback.py reads it).

Run once (the data then lives in the PostGIS volume; reload to refresh):
    docker compose run --rm app python -m scripts.load_master_plan [path/to/master_plan.gpkg]

Default path: cache/master_plan.gpkg. A GeoPackage is a SQLite database; its geometry is stored as a small
GPKG header followed by standard WKB, which PostGIS reads with ST_GeomFromWKB. We do NOT need GDAL/GeoPandas.
The layer is EPSG:28191 (Palestine grid); we store it in EPSG:4326 like the rest of the app and measure in
EPSG:32636 later (geo/helpers.summarise_layer), exactly like the live GeoMOLG data.
"""
import sqlite3
import sys
from pathlib import Path

from geo import db

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GPKG = ROOT / "cache" / "master_plan.gpkg"
TABLE = "approved_urban_master_plans__thematic______"   # the one feature table in this GeoPackage
BATCH = 1000

# landuse, community, governorate, status, approval year, then the geometry (Esri curves linearised,
# invalid shapes repaired, kept as areal, transformed to 4326 and forced to MultiPolygon).
INSERT = """
    INSERT INTO master_plan (landuse, community, governorate, status, approval_year, geom)
    VALUES (%s, %s, %s, %s, %s,
        ST_Multi(ST_CollectionExtract(
            ST_MakeValid(ST_Transform(ST_CurveToLine(ST_GeomFromWKB(%s, 28191)), 4326)), 3)))
"""


def wkb_from_gpkg(blob: bytes) -> bytes | None:
    """A GeoPackage geometry BLOB is: 'GP', version, flags, srs_id (4 bytes), an optional envelope, then
    standard WKB. Strip the header and return the WKB. None if the blob is not a GPKG geometry."""
    if blob is None or len(blob) < 8 or blob[:2] != b"GP":
        return None
    envelope_bytes = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}      # chosen by flag bits 1..3
    header_len = 8 + envelope_bytes.get((blob[3] >> 1) & 0x07, 0)
    return bytes(blob[header_len:])


def rows(gpkg: Path):
    """Yield (landuse, community, governorate, status, approval_year, wkb) from the GeoPackage."""
    con = sqlite3.connect(str(gpkg))
    con.text_factory = bytes          # read text as bytes so we decode UTF-8 ourselves (Arabic)
    sql = (f'SELECT LandUse_Arabic, CommunityName_Arabic, GovernorateName_Arabic, Status_Arabic, '
           f'ApprovalYear, geom FROM "{TABLE}"')
    try:
        for lu, cm, gv, st, ay, blob in con.execute(sql):
            wkb = wkb_from_gpkg(blob)
            if wkb is None:
                continue
            dec = lambda v: v.decode("utf-8", "replace") if isinstance(v, bytes) else v
            yield (dec(lu), dec(cm), dec(gv), dec(st), dec(ay), wkb)
    finally:
        con.close()


def insert_batch(conn, batch: list) -> int:
    """Insert one batch; if a row has a geometry PostGIS cannot read, skip just that row. Returns how
    many were inserted."""
    try:
        with conn.transaction():                 # savepoint: all-or-nothing for the fast path
            conn.cursor().executemany(INSERT, batch)
        return len(batch)
    except Exception:                            # one bad geometry aborts the batch: redo row by row
        done = 0
        for row in batch:
            try:
                with conn.transaction():
                    conn.cursor().execute(INSERT, row)
                done += 1
            except Exception as e:
                print(f"  skipped one feature ({type(e).__name__})")
        return done


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    gpkg = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_GPKG
    if not gpkg.exists():
        sys.exit(f"GeoPackage not found: {gpkg}\nPut master_plan.gpkg in cache/ or pass its path.")
    db.query("SELECT 1")                         # fail early with a clear message if PostGIS is down
    print(f"Loading {gpkg.name} into the master_plan table ...")
    inserted, batch = 0, []
    with db.separate_transaction() as conn:      # one long transaction, kept off the shared connection
        conn.execute("TRUNCATE master_plan")     # reload = replace
        for row in rows(gpkg):
            batch.append(row)
            if len(batch) >= BATCH:
                inserted += insert_batch(conn, batch)
                batch = []
                print(f"  {inserted} zones ...", end="\r")
        if batch:
            inserted += insert_batch(conn, batch)
    print(f"\nDone: {inserted} master-plan zones loaded.")


if __name__ == "__main__":
    main()
