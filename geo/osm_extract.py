"""OpenStreetMap data for ALL of Palestine from ONE file: Geofabrik's daily extract "Israel and Palestine"
(~120 MB), instead of hundreds of requests to the busy public Overpass servers.

    path, day = osm_extract.download()          # cache/geofabrik/, again when older than 7 days
    schools = osm_extract.facilities("schools")  # same dicts as osm_fallback.fetch_facilities
    roads = osm_extract.roads()                  # same dicts as osm_fallback.fetch_roads
    buildings = osm_extract.buildings(bbox)      # same dicts as osm_fallback.fetch_buildings

It is the same OpenStreetMap data with the same tags as the Overpass questions (FACILITY_TAGS, ROAD_CLASSES),
at most one day old. The file covers Israel too: scripts/load_osm.py clips everything to the West Bank and
Gaza outlines (geo/palestine.py), as before.

Uses the `osmium` command-line tool (Debian package osmium-tool, installed in the Docker image):
  osmium extract       cut the Palestine box out of the file (seconds)
  osmium tags-filter   keep only the objects with our tags
  osmium export        write them as GeoJSON, one feature per line
The app itself still uses Overpass for on-demand downloads (agent/osm_data.py, agent/built_data.py).
"""
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

import requests

from geo.osm_fallback import FACILITY_TAGS, ROAD_CLASSES, USER_AGENT
from geo.palestine import PALESTINE_BOX

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / "cache" / "geofabrik"
URL = os.getenv("GEOFABRIK_URL",
                "https://download.geofabrik.de/asia/israel-and-palestine/israel-and-palestine-latest.osm.pbf")
PBF = FOLDER / "israel-and-palestine-latest.osm.pbf"
BOX = FOLDER / "palestine_box.osm.pbf"           # the file cut to the Palestine box
MAX_AGE_DAYS = 7


# ------------------------------------------------------------------ the file
def _fresh(path: Path, max_age_days: float) -> bool:
    return path.exists() and time.time() - path.stat().st_mtime < max_age_days * 86400


def download(force: bool = False) -> tuple[Path, str]:
    """The extract on disk (downloaded again when older than MAX_AGE_DAYS or force). Returns (path, date)."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    if force or not _fresh(PBF, MAX_AGE_DAYS):
        part = PBF.with_suffix(".part")
        md5 = hashlib.md5()
        with requests.get(URL, headers={"User-Agent": USER_AGENT}, stream=True, timeout=(10, 120)) as r:
            r.raise_for_status()
            with open(part, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
                    md5.update(chunk)
        expected = requests.get(URL + ".md5", headers={"User-Agent": USER_AGENT}, timeout=30).text.split()[0]
        if md5.hexdigest() != expected:
            part.unlink()
            raise requests.RequestException("Geofabrik download damaged (checksum differs); run again")
        part.replace(PBF)
    return PBF, time.strftime("%Y-%m-%d", time.localtime(PBF.stat().st_mtime))


def _osmium(*args) -> None:
    subprocess.run(["osmium", *args, "--overwrite"], check=True, capture_output=True)


def _palestine_box() -> Path:
    """The extract cut to the Palestine box (made again when the extract is newer)."""
    if not BOX.exists() or BOX.stat().st_mtime < PBF.stat().st_mtime:
        b = PALESTINE_BOX                          # (min_lat, min_lon, max_lat, max_lon)
        _osmium("extract", "-b", f"{b[1]},{b[0]},{b[3]},{b[2]}", "--strategy", "smart", str(PBF), "-o", str(BOX))
    return BOX


def _features(name: str, filters: list[str], source: Path) -> list[dict]:
    """Objects of `source` matching the osmium tag filters, as GeoJSON features with ids like "n123", "w45",
    "a91" (an area: made from way 45 when even = 2 x 45 + 0, from relation 45 when odd = 2 x 45 + 1)."""
    filtered, out = FOLDER / f"{name}.osm.pbf", FOLDER / f"{name}.geojsonseq"
    _osmium("tags-filter", str(source), *filters, "-o", str(filtered))
    _osmium("export", str(filtered), "-f", "geojsonseq", "--add-unique-id=type_id", "-o", str(out))
    features = []
    with open(out, encoding="utf-8") as f:
        for line in f:
            line = line.lstrip("\x1e").strip()      # each line starts with a record separator
            if line:
                features.append(json.loads(line))
    return features


def _points(geometry: dict) -> list:
    """All [lon, lat] points of a Point, LineString, Polygon or MultiPolygon."""
    c, t = geometry["coordinates"], geometry["type"]
    if t == "Point":
        return [c]
    if t == "LineString":
        return c
    if t == "Polygon":
        return [p for ring in c for p in ring]
    return [p for poly in c for ring in poly for p in ring]


def _osm_id(feature: dict) -> str | None:
    """"node/1", "way/2", "relation/3"; None for an area made from a way (that way is already in the list)."""
    kind, number = feature["id"][0], int(feature["id"][1:])
    if kind == "a":
        return f"relation/{(number - 1) // 2}" if number % 2 else None
    return {"n": "node", "w": "way", "r": "relation"}[kind] + f"/{number}"


# ------------------------------------------------------------------ what load_osm saves
def facilities(facility_type: str) -> list[dict]:
    """Facilities of one type in the Palestine box, like osm_fallback.fetch_facilities: nodes as points,
    ways and relations as the centre of their bounding box (Overpass `out center`) with 'bounds'."""
    points = category_points(facility_type, FACILITY_TAGS[facility_type])
    # Keep the existing facility API stable; only business analysis retains tags.
    return [{k: v for k, v in point.items() if k != "tags"} for point in points]


def category_points(facility_type: str, tags: list[tuple[str, str]]) -> list[dict]:
    """Extract a category, retaining original tags for analysis and inspection."""
    filters = [f"nwr/{k}={v}" for k, v in tags]
    out = []
    for f in _features(facility_type, filters, _palestine_box()):
        props, osm_id = f["properties"], _osm_id(f)
        subtype = next((props[k] for k, v in tags if props.get(k) == v), None)
        if osm_id is None or subtype is None:      # a way's area copy, or only a node of a tagged way
            continue
        lons, lats = zip(*_points(f["geometry"]))
        facility = {"name": props.get("name:ar") or props.get("name", ""), "name_en": props.get("name:en", ""),
                    "type": facility_type, "subtype": subtype,
                    "lat": (min(lats) + max(lats)) / 2, "lon": (min(lons) + max(lons)) / 2,
                    "osm_id": osm_id, "tags": props}
        if not osm_id.startswith("node/"):
            facility["bounds"] = [min(lats), min(lons), max(lats), max(lons)]
        out.append(facility)
    return out


def roads() -> list[dict]:
    """Road centre lines (highway = one of ROAD_CLASSES) in the Palestine box, like osm_fallback.fetch_roads."""
    out = []
    for f in _features("roads", ["w/highway=" + ",".join(ROAD_CLASSES)], _palestine_box()):
        props = f["properties"]
        if not f["id"].startswith("w") or f["geometry"]["type"] != "LineString" \
                or props.get("highway") not in ROAD_CLASSES:
            continue
        out.append({"osm_id": f"way/{f['id'][1:]}", "highway": props["highway"],
                    "name": props.get("name:ar") or props.get("name", ""), "name_en": props.get("name:en", ""),
                    "geometry": f["geometry"]})
    return out


def buildings(bbox: tuple) -> list[dict]:
    """Building footprints (closed ways tagged building=*) in bbox, like osm_fallback.fetch_buildings."""
    part = FOLDER / "buildings_box.osm.pbf"
    _osmium("extract", "-b", f"{bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]}", "--strategy", "smart",
            str(_palestine_box()), "-o", str(part))
    out = []
    for f in _features("buildings", ["w/building"], part):
        ring = f["geometry"]["coordinates"]
        if not f["id"].startswith("w") or f["geometry"]["type"] != "LineString" or len(ring) < 4 \
                or ring[0] != ring[-1] or "building" not in f["properties"]:
            continue
        props = f["properties"]
        out.append({"osm_id": f"way/{f['id'][1:]}", "building": props.get("building", "yes"),
                    "levels": props.get("building:levels", ""),
                    "geometry": {"type": "Polygon", "coordinates": [ring]}})
    return out


# Outlines that can be a locality: local admin boundaries (admin_level 7-10; 2-6 are country / district),
# place areas, and named residential areas (camps are often mapped so).
OUTLINE_FILTERS = ["r/boundary=administrative", "wr/place=city,town,village,hamlet,suburb,neighbourhood,locality",
                   "wr/landuse=residential"]


def outlines() -> list[dict]:
    """Named areas in the Palestine box that may be the outline of a town, village or camp:
    {"osm_id", "kind" (admin_level N / place / landuse), "tags", "geometry" (MultiPolygon)}.
    scripts/load_osm.py matches them to localities BY NAME (an area is used only if its name matches)."""
    out = []
    for f in _features("outlines", OUTLINE_FILTERS, _palestine_box()):
        props = f["properties"]
        if f["id"][0] != "a" or f["geometry"]["type"] != "MultiPolygon" or not props.get("name"):
            continue
        level = props.get("admin_level", "")
        if props.get("boundary") == "administrative":
            if not level.isdigit() or int(level) < 7:
                continue
            kind = f"admin_level {level}"
        elif props.get("place"):
            kind = f"place={props['place']}"
        elif props.get("landuse") == "residential":
            kind = "landuse=residential"
        else:
            continue
        number = int(f["id"][1:])
        osm_id = f"relation/{(number - 1) // 2}" if number % 2 else f"way/{number // 2}"
        out.append({"osm_id": osm_id, "kind": kind, "tags": props, "geometry": f["geometry"]})
    return out
