"""Build the locality data for ALL of Palestine (run once; the CSV/GeoJSON it writes are committed).

    docker compose run --rm app python -m scripts.prepare_localities

What it does, step by step:
1. PCBS tables. For each of the 16 governorates PCBS publishes one table «Projected Mid-Year Population ...
   by Locality 2017-2026» (microdata.pcbs.gov.ps). We read the English and the Arabic page and join them
   by locality code -> code, Arabic name, English name, population 2017-2026, governorate.
2. Outlines. The 16 governorates from OpenStreetMap (Nominatim), simplified, saved to geo/data/palestine_regions.geojson (geo/palestine.py uses them).
3. Centre points. PCBS gives no coordinates, so we look for each locality in OpenStreetMap:
   a. OSM place points (city / town / village / hamlet ...) INSIDE the locality's governorate, matched by name;
   b. if none, a Nominatim search inside the governorate.
   If nothing matches well, or two different places match almost equally, the locality is written to
   pcbs_server/data/localities_review.csv for a person to check. We never invent coordinates.
   To fix one: fill lat and lon in localities_review.csv and run this script again.

Output: pcbs_server/data/localities.csv, population.csv, governorates.csv, localities_review.csv.
Downloads are kept in cache/localities/ so a second run does not download again (--fresh to redo).
"""
import csv
import html
import json
import re
import sys
import time
from pathlib import Path

import requests
from rapidfuzz import fuzz

from common.text import normalize
from geo import db
from geo.osm_fallback import run_query

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "pcbs_server" / "data"
CACHE = ROOT / "cache" / "localities"
REGIONS_FILE = ROOT / "geo" / "data" / "palestine_regions.geojson"
USER_AGENT = "PalGIS-Assistant/1.0 (university student project)"
PCBS_URL = "https://microdata.pcbs.gov.ps/statisticsIndicatorsTables.aspx?lang={lang}&table_id={table}"
YEARS = list(range(2017, 2027))     # the PCBS tables have 2017 ... 2026

# PCBS table id, OpenStreetMap relation id, Arabic name, English name, region (WB = West Bank, GZ = Gaza Strip)
GOVERNORATES = [
    (695, 4733520, "جنين", "Jenin", "WB"),
    (696, 4733527, "طوباس والأغوار الشمالية", "Tubas & Northern Valleys", "WB"),
    (697, 4733528, "طولكرم", "Tulkarm", "WB"),
    (698, 4733523, "نابلس", "Nablus", "WB"),
    (699, 4733526, "سلفيت", "Salfit", "WB"),
    (700, 4733524, "قلقيلية", "Qalqiliya", "WB"),
    (701, 4733525, "رام الله والبيرة", "Ramallah & Al-Bireh", "WB"),
    (702, 4733521, "أريحا والأغوار", "Jericho & Al-Aghwar", "WB"),
    (704, 4733518, "بيت لحم", "Bethlehem", "WB"),
    (705, 4733519, "الخليل", "Hebron", "WB"),
    (707, 4733522, "القدس", "Jerusalem", "WB"),
    (706, 4731200, "شمال غزة", "North Gaza", "GZ"),
    (708, 3935814, "غزة", "Gaza", "GZ"),
    (709, 4731198, "دير البلح", "Deir al-Balah", "GZ"),
    (710, 4731199, "خان يونس", "Khan Yunis", "GZ"),
    (711, 4731201, "رفح", "Rafah", "GZ"),
]
# (The West Bank and the Gaza Strip are made by joining their governorates, in geo/palestine.py:
#  the OSM relations for the two regions have wrong areas - 2,205 and 1,195 km² instead of ~5,655 and ~365.)

# Rows we keep exactly as they were (hand-checked names, spellings and centre points)
KEEP = {"301810", "301790"}

MATCH_MIN = 88          # name similarity (0-100) needed to accept an OSM place
CLOSE_SCORE = 4         # two different places within this many points of each other = unclear
SAME_PLACE_M = 1500     # two OSM points closer than this are the same place (e.g. a node and a duplicate)
GOV_MARGIN_M = 2500     # a place up to 2.5 km outside its governorate outline still counts
# When two places match equally, a city beats a town, a town beats a village, and so on
PLACE_RANK = {"city": 6, "town": 5, "village": 4, "hamlet": 3, "suburb": 3, "quarter": 3,
              "neighbourhood": 2, "locality": 2, "isolated_dwelling": 2, "farm": 2}


# ------------------------------------------------------------------ small helpers
def cached_get(name: str, url: str, **params) -> str:
    """Download a page once and keep it in cache/localities/."""
    path = CACHE / name
    if path.exists() and "--fresh" not in sys.argv:
        return path.read_text(encoding="utf-8")
    for attempt in range(4):
        try:
            r = requests.get(url, params=params or None, headers={"User-Agent": "Mozilla/5.0 " + USER_AGENT},
                             timeout=60)
            r.raise_for_status()
            break
        except requests.RequestException as e:
            print(f"  {name}: {type(e).__name__}, retrying ...")
            time.sleep(5 * (attempt + 1))
    else:
        raise SystemExit(f"Could not download {url}")
    r.encoding = "utf-8"
    path.write_text(r.text, encoding="utf-8")
    return r.text


def plain_arabic(text: str) -> str:
    """PCBS writes Arabic names with diacritics («رامَ الله»); we show them without («رام الله»)."""
    text = re.sub(r"[ً-ٰٟ]", "", text).replace("ـ", "")
    return re.sub(r"\s+", " ", text).strip()


def loose(text: str) -> str:
    """Name for matching: normalized, without «ال» / "al-" / "khirbet" and spaces (Beit Ur = Beitur)."""
    t = normalize(text)
    t = t.replace("ئ", "ي").replace("ؤ", "و").replace("ء", "")    # «الشاطىء» = «الشاطئ»
    t = re.sub(r"\b(خربه|خربة|khirbet|khirbat|kh\.|مخيم|camp|rc)\s*", "", t)
    t = re.sub(r"\b(ال|al |el |al-|el-|ad |an |ar |as |az |ash |at |adh )", "", t)
    return re.sub(r"[\s'’‘`\.\(\)]", "", t)


def similarity(a: str, b: str) -> float:
    """0-100 (fuzzy); 100 = same name written differently; 101 = exactly the same name."""
    if not a or not b:
        return 0
    if normalize(a) == normalize(b):
        return 101
    if loose(a) == loose(b):
        return 100
    return fuzz.ratio(loose(a), loose(b))


# ------------------------------------------------------------------ 1. PCBS tables
def table_rows(page: str) -> tuple[str, list[list[str]]]:
    """(table title, rows) from one PCBS table page. A row = [name, code, 2017, ..., 2026]."""
    title = re.search(r"class='HeaderNotes'>([^<]+)<", page).group(1).strip()
    rows = []
    for tr in re.findall(r"(?s)<tr>(.*?)</tr>", page):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", tr)]
        if len(cells) >= 12 and re.fullmatch(r"\d{5,6}", cells[1]):   # data rows only (locality code)
            cells[1] = cells[1].zfill(6)     # Jenin's codes start with 0 and the page drops it: 10010 -> 010010
            rows.append(cells[:12])
    return title, rows


def read_pcbs() -> tuple[list[dict], dict]:
    localities, populations, seen = [], {}, set()
    for table, _, gov_ar, gov_en, region in GOVERNORATES:
        url_en = PCBS_URL.format(lang="en", table=table)
        title_en, rows_en = table_rows(cached_get(f"pcbs_{table}_en.html", url_en))
        _, rows_ar = table_rows(cached_get(f"pcbs_{table}_ar.html", PCBS_URL.format(lang="ar", table=table)))
        names_ar = {r[1]: plain_arabic(r[0]) for r in rows_ar}
        assert rows_en, f"PCBS table {table} is empty"
        published = re.search(r"Publish Date:\s*([\d-]+)", cached_get(f"pcbs_{table}_en.html", url_en))
        title = f"PCBS – {title_en.replace('Mid -Year', 'Mid-Year')}" + (f" (published {published.group(1)})" if published else "")
        for name_en, code, *values in rows_en:
            assert code not in seen, f"duplicate code {code}"
            assert code in names_ar, f"code {code} has no Arabic name"
            seen.add(code)
            numbers = [int(v.replace(",", "")) for v in values]   # fails loudly if PCBS changes the format
            localities.append({"pcbs_code": code, "name_ar": names_ar[code], "name_en": name_en,
                               "governorate": gov_ar, "region": region, "table": table})
            populations[code] = {"values": numbers, "title": title, "url": url_en}
        print(f"PCBS {table} {gov_en}: {len(rows_en)} localities")
    return localities, populations


# ------------------------------------------------------------------ 2. outlines
def nominatim_lookup(relation: int) -> dict:
    text = cached_get(f"osm_relation_{relation}.json", "https://nominatim.openstreetmap.org/lookup",
                      osm_ids=f"R{relation}", format="jsonv2", polygon_geojson=1, polygon_threshold=0.0003)
    time.sleep(1)
    return json.loads(text)[0]["geojson"]


def write_regions() -> None:
    features = []
    for table, relation, name_ar, name_en, region in GOVERNORATES:
        features.append({"type": "Feature", "geometry": nominatim_lookup(relation),
                         "properties": {"key": f"GOV-{table}", "kind": "governorate", "name_ar": name_ar,
                                        "name_en": name_en, "region": region, "osm_relation": relation}})
    REGIONS_FILE.parent.mkdir(exist_ok=True)
    REGIONS_FILE.write_text(json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False),
                            encoding="utf-8")
    print(f"Wrote {REGIONS_FILE.relative_to(ROOT)} ({REGIONS_FILE.stat().st_size // 1024} KB)")


# ------------------------------------------------------------------ 3. centre points
PLACES_QUERY = """[out:json][timeout:180];
(nwr["place"~"^(city|town|village|hamlet|suburb|quarter|neighbourhood|isolated_dwelling|locality|farm)$"]["name"]({b});
 nwr["landuse"="residential"]["name"~"مخيم|[Cc]amp"]({b});
 nwr["amenity"="refugee_site"]({b});
 nwr["landuse"="brownfield"]["name"]({b});
 rel["boundary"="administrative"]["admin_level"~"^(7|8|9)$"]({b}););
out center tags;"""
# (In Gaza many towns are no longer tagged place=*: since the war they are often mapped as
#  landuse=brownfield, so we look at those too. Ways and relations give their centre point.)
BOXES = {"WB": "31.30,34.85,32.60,35.60", "GZ": "31.20,34.20,31.62,34.60"}


def osm_places() -> list[dict]:
    path = CACHE / "osm_places.json"
    if path.exists() and "--fresh" not in sys.argv:
        return json.loads(path.read_text(encoding="utf-8"))
    places = []
    for region, b in BOXES.items():
        for attempt in range(6):
            try:
                places += run_query(PLACES_QUERY.format(b=b), timeout=(10, 200))
                break
            except requests.RequestException as e:
                print(f"  Overpass busy ({e}); waiting {30 * (attempt + 1)} s ...")
                time.sleep(30 * (attempt + 1))
        else:
            raise SystemExit("Overpass did not answer; try again later.")
    path.write_text(json.dumps(places, ensure_ascii=False), encoding="utf-8")
    return places


def place_names(tags: dict) -> list[str]:
    names = []
    for k, v in tags.items():
        if k in ("name", "official_name", "alt_name", "old_name", "short_name", "loc_name") or \
                (k.startswith(("name:", "alt_name:", "old_name:", "official_name:")) and k.split(":")[1] in ("ar", "en")):
            v = re.sub("[‎‏‪-‮⁦-⁩]", "", v)   # invisible direction marks
            names += [n.strip() for n in v.split(";") if n.strip()]
    return names


def is_camp(*names: str) -> bool:
    """True if a name says refugee camp: «مخيم ...», "... Camp", "... RC"."""
    return any(re.search(r"مخيم|\bcamp\b|\brc\b", normalize(n)) for n in names)


def is_settlement(tags: dict) -> bool:
    """Israeli settlements are never PCBS localities: their main name is in Hebrew or says «مستوطنة»."""
    name = tags.get("name", "")
    return bool(re.search("[֐-׿]", name)) or "مستوطنة" in name or "مستوطنة" in tags.get("name:ar", "")


def governorate_of_points(points: list[tuple]) -> list[set]:
    """For each (lon, lat): the set of governorate keys whose outline is within GOV_MARGIN_M (PostGIS)."""
    rows = db.query(f"""
        SELECT n.i, r.key FROM unnest(%(lons)s::float8[], %(lats)s::float8[]) WITH ORDINALITY AS n(lon, lat, i)
        JOIN regions r ON r.kind = 'governorate'
         AND ST_DWithin(ST_Transform(r.geom, 32636),
                        ST_Transform(ST_SetSRID(ST_MakePoint(n.lon, n.lat), 4326), 32636), {GOV_MARGIN_M})""",
        {"lons": [p[0] for p in points], "lats": [p[1] for p in points]})
    out = [set() for _ in points]
    for r in rows:
        out[r["i"] - 1].add(r["key"])
    return out


def far_apart(a: dict, b: dict) -> bool:
    # flat distance is fine for this check (a few km in Palestine): 1 degree latitude ~ 111 km
    dy = (a["lat"] - b["lat"]) * 111_000
    dx = (a["lon"] - b["lon"]) * 94_000
    return (dx * dx + dy * dy) ** 0.5 > SAME_PLACE_M


def name_parts(name: str) -> list[str]:
    """Shorter forms of a long PCBS name, tried only if the full name finds nothing:
    «بيت قاد (الجنوبي)» -> «بيت قاد», «الجنوبي»;  «هندازة وبريضعة» -> «هندازة», «بريضعة»."""
    pieces = [re.sub(r"\(.*?\)", " ", name).strip()] + re.findall(r"\((.*?)\)", name)
    parts = []
    for piece in pieces:
        # split on "and": Arabic «و» joined to the next word (not «وادي»), English "and", or " - "
        parts += [p.strip() for p in re.split(r"\s+و(?!ادي)(?=\S)|\s+and\s+|\s+-\s+", piece)]
    return [p for p in dict.fromkeys(parts) if p and p != name and len(loose(p)) >= 3]


def score(forms: list[str], names: list[str]) -> float:
    return max((similarity(f, n) for f in forms for n in names), default=0)


def best_osm_match(loc: dict, candidates: list[dict]) -> tuple[dict | None, str]:
    """(place, "") if one place clearly matches; (None, reason) otherwise.
    The Arabic PCBS name is tried first (it is the official one), then the English one; the full
    name first, then its parts (parts must match exactly)."""
    tries = [("full", [loc["name_ar"]], [loc["name_en"]], MATCH_MIN),
             ("part", name_parts(loc["name_ar"]), name_parts(loc["name_en"]), 100)]
    for label, forms_ar, forms_en, need in tries:
        for lang, forms in (("Arabic", forms_ar), ("English", forms_en)):
            if not forms:
                continue
            hits = sorted(((score(forms, c["names"]), c) for c in candidates), key=lambda h: (-h[0], -h[1]["rank"]))
            hits = [h for h in hits if h[0] >= need]
            if not hits:
                continue
            best_score, best = hits[0]
            rivals = [c for s, c in hits[1:]
                      if s >= best_score - CLOSE_SCORE and c["rank"] >= best["rank"] and far_apart(c, best)]
            if rivals:
                names = "; ".join(f"{c['names'][0]} ({c['lat']:.4f},{c['lon']:.4f})" for c in [best] + rivals[:3])
                return None, f"several OSM places match: {names}"
            return {**best, "score": best_score, "how": f"{label} {lang} name"}, ""
    return None, "no OSM place with this name in the governorate"


def nominatim_match(loc: dict, gov_box: tuple) -> dict | None:
    """Nominatim search for a settlement with this name inside the governorate's box."""
    min_lon, min_lat, max_lon, max_lat = gov_box
    for q in (loc["name_ar"], loc["name_en"]):
        text = cached_get(f"nominatim_{loc['pcbs_code']}_{'ar' if q == loc['name_ar'] else 'en'}.json",
                          "https://nominatim.openstreetmap.org/search", q=q, format="jsonv2", limit=5,
                          viewbox=f"{min_lon},{min_lat},{max_lon},{max_lat}", bounded=1)
        time.sleep(1)
        for hit in json.loads(text):
            name = hit.get("name") or ""
            if hit.get("category") in ("place", "boundary", "landuse") \
                    and is_camp(name) == is_camp(loc["name_ar"], loc["name_en"]) \
                    and max(similarity(loc["name_ar"], name),
                                                                   similarity(loc["name_en"], name)) >= MATCH_MIN:
                return {"lat": float(hit["lat"]), "lon": float(hit["lon"]), "names": [name],
                        "source": "nominatim", "how": f"Nominatim {hit.get('category')}={hit.get('type')}",
                        "osm": f"{hit.get('osm_type')}/{hit.get('osm_id')}", "score": 0}
    return None


def find_points(localities: list[dict]) -> tuple[list[dict], list[dict]]:
    from geo import palestine   # loads geo/data/palestine_regions.geojson into the regions table
    palestine.ensure_loaded()
    raw = [e for e in osm_places() if e.get("tags", {}).get("name") and not is_settlement(e["tags"])]
    unique = {(e["type"], e["id"]): e for e in raw}.values()
    places = [{"lat": e.get("lat") or e["center"]["lat"], "lon": e.get("lon") or e["center"]["lon"],
               "names": place_names(e["tags"]), "osm": f"{e['type']}/{e['id']}", "source": "osm",
               "rank": PLACE_RANK.get(e["tags"].get("place"), 1),
               "camp": e["tags"].get("amenity") == "refugee_site" or is_camp(*place_names(e["tags"]))}
              for e in unique if e.get("lat") or e.get("center")]
    for p, govs in zip(places, governorate_of_points([(p["lon"], p["lat"]) for p in places])):
        p["govs"] = govs
    print(f"OSM: {len(places)} named place points")
    boxes = {r["key"]: (r["x1"], r["y1"], r["x2"], r["y2"]) for r in db.query(
        "SELECT key, ST_XMin(geom) x1, ST_YMin(geom) y1, ST_XMax(geom) x2, ST_YMax(geom) y2 "
        "FROM regions WHERE kind = 'governorate'")}
    review_fixes = read_review_fixes()

    found, review = [], []
    for loc in localities:
        gov_key = f"GOV-{loc['table']}"
        if loc["pcbs_code"] in review_fixes:
            found.append({**loc, **review_fixes[loc["pcbs_code"]], "names": [], "source": "manual"})
            continue
        # a refugee camp only matches a camp, a town only a place that is not a camp
        # (so «مخيم قلنديا» and «قلنديا» are never mixed up)
        candidates = [p for p in places if gov_key in p["govs"] and p["camp"] == is_camp(loc["name_ar"], loc["name_en"])]
        match, problem = best_osm_match(loc, candidates)
        if match is None and problem.startswith("no OSM"):
            match = nominatim_match(loc, boxes[gov_key])
            if match and gov_key not in governorate_of_points([(match["lon"], match["lat"])])[0]:
                match, problem = None, "Nominatim place is outside the governorate"
        if match:
            found.append({**loc, "lat": round(match["lat"], 5), "lon": round(match["lon"], 5),
                          "names": match["names"], "source": match["source"], "how": match.get("how", ""),
                          "osm": match.get("osm", ""), "score": match.get("score", "")})
        else:
            review.append({**loc, "problem": problem})
    return one_locality_per_place(found, review)


def one_locality_per_place(found: list[dict], review: list[dict]) -> tuple[list[dict], list[dict]]:
    """Two PCBS localities must not get the same OSM place (e.g. «تقوع» and «خربة تقوع»).
    The one that matched clearly better keeps it; the others go to the review list."""
    by_place = {}
    for loc in found:
        if loc["source"] != "manual":
            by_place.setdefault(loc["osm"], []).append(loc)
    drop = set()
    for locs in by_place.values():
        if len(locs) < 2:
            continue
        def strength(l):   # full name > part of the name, Arabic > English, then the score
            return l["how"].startswith("full"), "Arabic" in l["how"], l["score"] or 0
        locs.sort(key=strength, reverse=True)
        clear_winner = strength(locs[0]) > strength(locs[1])
        for loc in (locs[1:] if clear_winner else locs):
            drop.add(loc["pcbs_code"])
            others = ", ".join(l["pcbs_code"] for l in locs if l is not loc)
            review.append({**loc, "problem": f"same OSM place ({loc['osm']}) as {others}"})
    return [l for l in found if l["pcbs_code"] not in drop], review


def read_review_fixes() -> dict:
    """Coordinates a person typed into localities_review.csv (lat and lon filled)."""
    path = DATA / "localities_review.csv"
    if not path.exists():
        return {}
    fixes = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("lat") and row.get("lon"):
                fixes[row["pcbs_code"]] = {"lat": float(row["lat"]), "lon": float(row["lon"])}
    return fixes


# ------------------------------------------------------------------ write the CSV files
def alt_names(loc: dict) -> str:
    names = [loc["name_ar"], loc["name_en"]] + [n for n in loc["names"]]
    out, seen = [], set()
    for n in names:
        if n and normalize(n) not in seen:
            seen.add(normalize(n))
            out.append(n.replace("|", " "))
    return "|".join(out)


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


# ------------------------------------------------------------------ 4. school enrolment per governorate
ENROLMENT_URL = "https://pcbs.gov.ps/Portals/_Rainbow/Documents/Basic_Students_en.html"
ENROLMENT_TITLE = ("PCBS – Distribution of Basic Stage Students in Schools in Palestine by Supervising Authority, "
                   "Region and Governorate, 2011/2012-2024/2025 (all supervising authorities; students in the "
                   "governorate's schools)")
ENROLMENT_YEARS = ["2022/2023", "2023/2024", "2024/2025"]
# how the PCBS page writes some governorate names
ENROLMENT_NAMES = {"Dier al Balah": "Deir al-Balah", "Jerusalem**": "Jerusalem",
                   "Jericho & Al Aghwar": "Jericho & Al-Aghwar"}


def write_enrolment() -> None:
    """Basic-stage students per governorate (first block of the page = all supervising authorities).
    A row has the name, then 14 columns per sex (both sexes, males, females), one per school year 2011/2012 ... 2024/2025."""
    page = cached_get("basic_students_en.html", ENROLMENT_URL)
    gov_ar = {en: ar for _, _, ar, en, _ in GOVERNORATES}
    all_years = [f"{y}/{y + 1}" for y in range(2011, 2025)]
    rows, done = [], set()
    for tr in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", page):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", tr)]
        if len(cells) != 1 + 3 * len(all_years):
            continue
        name = ENROLMENT_NAMES.get(cells[0], cells[0])
        if name not in gov_ar or name in done:      # only the first block (all authorities)
            continue
        done.add(name)
        for year in ENROLMENT_YEARS:
            value = cells[1 + all_years.index(year)].replace(",", "")     # first 14 columns = both sexes
            if value.isdigit():                      # ".." = not published (Gaza after 2023)
                rows.append({"governorate": gov_ar[name], "school_year": year, "basic_stage_students": value,
                             "source_title": ENROLMENT_TITLE, "source_url": ENROLMENT_URL})
    assert len(done) == len(GOVERNORATES), f"enrolment: found only {sorted(done)}"
    write_csv(DATA / "enrolment.csv", ["governorate", "school_year", "basic_stage_students", "source_title",
                                       "source_url"], rows)
    print(f"Enrolment: {len(rows)} rows for {len(done)} governorates")


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    localities, populations = read_pcbs()
    assert len({l["table"] for l in localities}) == len(GOVERNORATES)

    # the two pilot localities must keep exactly the figures we checked before
    with open(DATA / "population.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["pcbs_code"] in KEEP:
                assert populations[row["pcbs_code"]]["values"][int(row["year"]) - 2017] == int(row["population"]), row
    with open(DATA / "localities.csv", encoding="utf-8") as f:
        kept = {r["pcbs_code"]: r for r in csv.DictReader(f) if r["pcbs_code"] in KEEP}

    if not REGIONS_FILE.exists() or "--fresh" in sys.argv:
        write_regions()
    found, review = find_points([l for l in localities if l["pcbs_code"] not in KEEP])

    rows = list(kept.values())
    for loc in found:
        rows.append({**loc, "alt_names": alt_names(loc), "type": "camp" if is_camp(loc["name_ar"], loc["name_en"]) else ""})
    order = {l["pcbs_code"]: i for i, l in enumerate(localities)}
    rows.sort(key=lambda r: order[r["pcbs_code"]])
    write_csv(DATA / "localities.csv",
              ["pcbs_code", "name_ar", "name_en", "alt_names", "governorate", "type", "lat", "lon"], rows)

    pop_rows = [{"pcbs_code": code, "year": year, "population": p["values"][i], "data_type": "projection",
                 "source_title": p["title"], "source_url": p["url"]}
                for code, p in populations.items() for i, year in enumerate(YEARS)]
    write_csv(DATA / "population.csv",
              ["pcbs_code", "year", "population", "data_type", "source_title", "source_url"], pop_rows)

    write_enrolment()
    write_csv(DATA / "governorates.csv", ["key", "name_ar", "name_en", "region", "pcbs_table"],
              [{"key": f"GOV-{t}", "name_ar": ar, "name_en": en, "region": reg, "pcbs_table": t}
               for t, _, ar, en, reg in GOVERNORATES])

    write_csv(CACHE / "matches.csv", ["pcbs_code", "name_ar", "name_en", "governorate", "how", "score", "osm",
                                      "names", "lat", "lon"], [{**r, "names": " | ".join(r["names"][:4])} for r in found])
    for r in review:
        r.update(lat="", lon="")
    write_csv(DATA / "localities_review.csv",
              ["pcbs_code", "name_ar", "name_en", "governorate", "problem", "lat", "lon"], review)

    sources = {}
    for r in found:
        sources[r["source"]] = sources.get(r["source"], 0) + 1
    print(f"\nPCBS localities: {len(localities)}")
    print(f"With a centre point: {len(rows)} (kept {len(kept)}, {sources})")
    print(f"Need review (pcbs_server/data/localities_review.csv): {len(review)}")


if __name__ == "__main__":
    main()
