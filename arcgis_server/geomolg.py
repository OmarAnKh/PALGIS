"""GeoMOLG: official map layers of the Ministry of Local Government, read through ArcGIS REST.

GeoMOLG (https://geomolg.ps) has official planning layers that OpenStreetMap does not have: master-plan land
use with each zone's building rules, Areas A/B/C, agricultural land value, nature reserves, land cover,
archaeological sites, and MoLG's own building footprints. The layers we use are the rows of
arcgis_server/layers.csv (add a row to use another layer; `python -m scripts.check_servers` tests them).

Used by the arcgis MCP server (arcgis_server/server.py: small answers at a point) and directly by the agent
(agent/tools.py geomolg_in_area: many features, like the Overpass downloads in agent/built_data.py).

Access: the ArcGIS services answer only with a token. It goes in .env as GEOMOLG_TOKEN (never in the code).
Without it, or if GeoMOLG does not answer, every function returns status "not_available" with the reason,
and the rest of the app keeps working (golden rule 10).

Geometry: we ask ArcGIS for lon/lat (outSR=4326) GeoJSON; PostGIS measures it in metres (geo/helpers.py).
"""
import csv
import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

BASE_URL = os.getenv("GEOMOLG_URL", "https://orthophotos.geomolg.ps/adaptor/rest/services").rstrip("/")
HEADERS = {"User-Agent": "PalGIS-Assistant/1.0 (student project)"}
TIMEOUT_S = 30
PAGE_SIZE = 1000          # features per request (the server may send fewer: then we ask for the next page)
MAX_FEATURES = 20000      # stop after this many (the answer then says the result is cut short)
CACHE_SECONDS = 24 * 3600
SOURCE_TITLE = "GeoMOLG – Ministry of Local Government (وزارة الحكم المحلي)"
SOURCE_URL = "https://geomolg.ps"
LAYERS_CSV = Path(__file__).with_name("layers.csv")

NO_TOKEN = {"status": "not_available", "source": "GeoMOLG",
            "reason": "لا يوجد تصريح وصول لطبقات جيومولج (GEOMOLG_TOKEN غير مضبوط) / "
                      "No access to the GeoMOLG layers (GEOMOLG_TOKEN is not set)"}
DOWN = {"status": "not_available", "source": "GeoMOLG",
        "reason": "خدمة جيومولج لا تستجيب حالياً / The GeoMOLG service is not answering right now"}

_cache = {}   # (layer key, rounded box) -> (time, result): one download is reused for a day


def load_layers() -> dict:
    """The catalogue: layer key -> its row in layers.csv (point_fields as a list)."""
    with LAYERS_CSV.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row["point_fields"] = [x for x in row["point_fields"].split("|") if x]
    return {row["key"]: row for row in rows}


LAYERS = load_layers()


def token() -> str:
    return os.getenv("GEOMOLG_TOKEN", "").strip()


def layer_info(key: str) -> dict:
    """What the answer needs to know about a layer (names, geometry, coverage, source)."""
    row = LAYERS[key]
    return {"layer": key, "name_ar": row["name_ar"], "name_en": row["name_en"], "geometry": row["geometry"],
            "coverage": row["coverage"], "source_title": SOURCE_TITLE, "source_url": SOURCE_URL}


def list_layers() -> dict:
    """All catalogue layers and whether we can reach them (a token is set)."""
    return {"status": "ok" if token() else "not_available", "access": bool(token()),
            "layers": [{**layer_info(k), "use_for": LAYERS[k]["use_for"],
                        "openstreetmap_has_it": LAYERS[k]["osm_has"]} for k in LAYERS]}


# ------------------------------------------------------------------ one ArcGIS request
def _query(key: str, params: dict) -> dict:
    """GET .../<service>/MapServer/<layer>/query. Raises RuntimeError if ArcGIS sends back an error."""
    row = LAYERS[key]
    url = f"{BASE_URL}/{row['service']}/MapServer/{row['layer_id']}/query"
    r = requests.get(url, params={**params, "token": token()}, headers=HEADERS, timeout=TIMEOUT_S)
    r.raise_for_status()
    data = r.json()
    if "error" in data:   # ArcGIS answers HTTP 200 with {"error": {...}} (e.g. 498/499 = token problem)
        err = data["error"]
        raise RuntimeError(f"ArcGIS error {err.get('code')}: {err.get('message')}")
    return data


def clean(attributes: dict) -> dict:
    """ArcGIS attributes for the model: no empty values, no table prefix, spaces instead of _
    («Regulations_02.عدد_الطوابق» -> «عدد الطوابق»)."""
    out = {}
    for name, value in attributes.items():
        if value in (None, "", " "):
            continue
        out[name.split(".")[-1].replace("_", " ").strip()] = value
    return out


# ------------------------------------------------------------------ what is at a point
def at_point(lat: float, lon: float, keys: list[str] | None = None) -> dict:
    """The attributes of every catalogue layer (with point_fields) at a point.
    -> {"status": "ok", "layers": [{"layer", "name_ar", "name_en", "found", "features": [...]}, ...]}"""
    if not token():
        return NO_TOKEN
    keys = [k for k in (keys or LAYERS) if k in LAYERS and LAYERS[k]["point_fields"]]
    if not keys:
        return {"status": "unknown_layer", "known_layers": [k for k in LAYERS if LAYERS[k]["point_fields"]]}
    results, failed = [], 0
    for key in keys:
        info = layer_info(key)
        try:
            data = _query(key, {"geometry": f"{lon},{lat}", "geometryType": "esriGeometryPoint", "inSR": 4326,
                                "spatialRel": "esriSpatialRelIntersects", "returnGeometry": "false",
                                "outFields": ",".join(LAYERS[key]["point_fields"]), "f": "json"})
        except (requests.RequestException, RuntimeError, ValueError) as e:
            failed += 1
            results.append({"layer": key, "name_ar": info["name_ar"], "name_en": info["name_en"],
                            "status": "error", "message": str(e)[:150]})
            continue
        features = [clean(f.get("attributes", {})) for f in data.get("features", [])][:3]
        results.append({"layer": key, "name_ar": info["name_ar"], "name_en": info["name_en"],
                        "coverage": info["coverage"], "found": bool(features), "features": features})
    if failed == len(keys):
        return {**DOWN, "error": results[0].get("message", "")}
    return {"status": "ok", "lat": lat, "lon": lon, "layers": results,
            "source_title": SOURCE_TITLE, "source_url": SOURCE_URL}


# ------------------------------------------------------------------ all features in a box
def features_in_box(key: str, bbox: tuple) -> dict:
    """Every feature of one layer touching bbox = (min_lat, min_lon, max_lat, max_lon), as GeoJSON features
    in lon/lat with properties {"category", "category_en", "name"} (the layer's fields in layers.csv).
    -> {"status": "ok", "layer": {...}, "features": [...], "count", "truncated", "source"}"""
    if key not in LAYERS:
        return {"status": "unknown_layer", "known_layers": list(LAYERS)}
    if not token():
        return NO_TOKEN
    cache_key = (key, tuple(round(v, 3) for v in bbox))
    saved = _cache.get(cache_key)
    if saved and time.time() - saved[0] < CACHE_SECONDS:
        return {**saved[1], "source": "saved GeoMOLG download (less than a day old)"}
    row = LAYERS[key]
    fields = {"category": row["category_field"], "category_en": row["category_en_field"], "name": row["name_field"]}
    params = {"geometry": f"{bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]}", "geometryType": "esriGeometryEnvelope",
              "inSR": 4326, "outSR": 4326, "spatialRel": "esriSpatialRelIntersects", "returnGeometry": "true",
              "outFields": ",".join(f for f in fields.values() if f) or "*", "geometryPrecision": 6,
              "resultRecordCount": PAGE_SIZE, "f": "geojson"}
    features, truncated, first_of_last_page = [], False, None
    try:
        while True:
            data = _query(key, {**params, "resultOffset": len(features)})
            page = data.get("features", [])
            if not page or json.dumps(page[0]) == first_of_last_page:   # no more, or paging not supported
                break
            first_of_last_page = json.dumps(page[0])
            features += page
            if len(features) >= MAX_FEATURES:
                truncated = True
                break
            # ArcGIS says when it held features back (its page limit can be below PAGE_SIZE)
            more = data.get("exceededTransferLimit") or (data.get("properties") or {}).get("exceededTransferLimit")
            if not more and len(page) < PAGE_SIZE:
                break
    except (requests.RequestException, RuntimeError, ValueError) as e:
        return {**DOWN, "error": str(e)[:200]}
    out = [{"type": "Feature", "geometry": f["geometry"],
            "properties": {name: (f.get("properties") or {}).get(field) for name, field in fields.items() if field}}
           for f in features if f.get("geometry")]
    result = {"status": "ok", "layer": layer_info(key), "features": out[:MAX_FEATURES], "count": len(out),
              "truncated": truncated, "source": f"GeoMOLG, downloaded {time.strftime('%Y-%m-%d')}"}
    if len(_cache) >= 30:   # keep memory small: forget the oldest download
        _cache.pop(min(_cache, key=lambda k: _cache[k][0]))
    _cache[cache_key] = (time.time(), result)
    return result
