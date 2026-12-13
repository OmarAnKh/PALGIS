"""GeoMOLG: official map layers of the Ministry of Local Government, read through ArcGIS REST.

GeoMOLG (https://geomolg.ps) has official planning layers that OpenStreetMap does not have: master-plan land
use with each zone's building rules, Areas A/B/C, agricultural land value, nature reserves, land cover,
archaeological sites, and MoLG's own building footprints. The layers we use are the rows of
arcgis_server/layers.csv (add a row to use another layer; `python -m scripts.check_servers` tests them).

Used by the arcgis MCP server (arcgis_server/server.py: small answers at a point) and directly by the agent
(agent/tools.py geomolg_in_area: many features, like the Overpass downloads in agent/built_data.py).

Access: the ArcGIS services answer only with a token, in this order of preference:
  1. GEOMOLG_USERNAME + GEOMOLG_PASSWORD in .env: we log in to the token service ourselves, renew the token
     before it ends and once more if ArcGIS refuses it (498/499);
  2. a ready token in GEOMOLG_TOKEN (it cannot be renewed);
  3. the PUBLIC token the open GeoMOLG viewer (geomolg.ps) carries in its Geocortex site config: no account
     needed, re-read when a token rotates. Turn it off with GEOMOLG_PUBLIC=0.
Never put a token in the code. If none of these works, or GeoMOLG does not answer, every function returns
status "not_available" with the reason, and the rest of the app keeps working (golden rule 10).

Geometry: we ask ArcGIS for lon/lat (outSR=4326) GeoJSON; PostGIS measures it in metres (geo/helpers.py).
"""
import csv
import json
import os
import re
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
            "reason": "لا يوجد تصريح وصول لطبقات جيومولج (GEOMOLG_USERNAME/GEOMOLG_PASSWORD أو GEOMOLG_TOKEN "
                      "غير مضبوط) / No access to the GeoMOLG layers (GEOMOLG_USERNAME/GEOMOLG_PASSWORD or "
                      "GEOMOLG_TOKEN is not set)"}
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


# ------------------------------------------------------------------ access (login -> token)
# The token service sits next to the REST folder: .../adaptor/rest/services -> .../adaptor/tokens/generateToken
TOKEN_URL = os.getenv("GEOMOLG_TOKEN_URL", BASE_URL.replace("/rest/services", "/tokens/generateToken"))
TOKEN_MINUTES = 60        # we ask for a 1-hour token and renew it 5 minutes before it ends
RENEW_BEFORE_S = 5 * 60
TOKEN_ERRORS = (498, 499)  # ArcGIS: 498 = token invalid or expired, 499 = token required
WAIT_AFTER_FAILED_LOGIN_S = 5 * 60   # a wrong password is not tried again for 5 minutes (the account could lock)

# the token we got with the username/password, when it ends, and the last failed login (time, message)
_login = {"token": "", "expires": 0.0, "failed_at": 0.0, "failure": ""}

# Public fallback: the open GeoMOLG viewer (geomolg.ps) reaches the same ArcGIS layers with a public app
# token that it carries in its Geocortex site config. We read that token so the app works with NO GeoMOLG
# account and NO token in .env. If GeoMOLG rotates it, we fetch it again (public_token(force=True), triggered
# by an ArcGIS 498/499). Turn it off with GEOMOLG_PUBLIC=0 (the tests do, to stay offline).
PUBLIC_CONFIG_URL = os.getenv(
    "GEOMOLG_PUBLIC_CONFIG_URL",
    "https://geomolg.ps/Geocortex/Essentials/REST/sites/A3/map?f=json")
PUBLIC_TOKEN_CACHE_S = 3600   # re-read the public config at most once an hour
_public = {"token": "", "fetched": 0.0}


def public_enabled() -> bool:
    """Whether to fall back to the public viewer token (default yes; GEOMOLG_PUBLIC=0 turns it off)."""
    return os.getenv("GEOMOLG_PUBLIC", "1").strip() != "0"


def public_token(force: bool = False) -> str:
    """The public token from the open GeoMOLG viewer config (no account needed), cached for an hour.
    Returns "" if the config cannot be read or the fallback is turned off. Pass force=True to re-fetch
    after a rotated token. The config's connectionString ends with «...;tokenUrl=;token=XXXX.»."""
    if not public_enabled():
        return ""
    if not force and _public["token"] and time.time() - _public["fetched"] < PUBLIC_TOKEN_CACHE_S:
        return _public["token"]
    try:
        r = requests.get(PUBLIC_CONFIG_URL, headers=HEADERS, timeout=TIMEOUT_S)
        r.raise_for_status()
        match = re.search(r";token=([^;\"]+)", r.text)
        if match:
            _public["token"] = match.group(1)
            _public["fetched"] = time.time()
    except (requests.RequestException, ValueError):
        pass   # keep any token we already have; upstream returns a DOWN message when there is none
    return _public["token"]


def username() -> str:
    return os.getenv("GEOMOLG_USERNAME", "").strip()


def referer() -> str:
    """Our tokens are tied to this Referer; every request sends it."""
    return os.getenv("GEOMOLG_REFERER", "https://palgis.local").strip()


def has_access() -> bool:
    """True when we can get a token: a username + password (preferred: the token renews itself), a ready
    token in .env, or the public viewer token (no account needed)."""
    if (username() and os.getenv("GEOMOLG_PASSWORD")) or os.getenv("GEOMOLG_TOKEN", "").strip():
        return True
    return bool(public_token())


def token_is_renewable() -> bool:
    """True when token(renew=True) can produce a *different* token (so a 498/499 is worth retrying):
    our own login re-issues one, or the public viewer token can be re-fetched. A ready GEOMOLG_TOKEN on
    its own (no login, no public fallback) cannot be renewed."""
    return bool((username() and os.getenv("GEOMOLG_PASSWORD")) or public_enabled())


def _new_token() -> None:
    """Log in to the ArcGIS token service (POST, so the password is not in the URL) and keep the token."""
    if time.time() - _login["failed_at"] < WAIT_AFTER_FAILED_LOGIN_S:
        raise RuntimeError(_login["failure"] + " (not tried again for a few minutes)")
    r = requests.post(TOKEN_URL, data={"username": username(), "password": os.getenv("GEOMOLG_PASSWORD", ""),
                                       "client": "referer", "referer": referer(),
                                       "expiration": TOKEN_MINUTES, "f": "json"},
                      headers={**HEADERS, "Referer": referer()}, timeout=TIMEOUT_S)
    r.raise_for_status()
    data = r.json()
    if "token" not in data:   # wrong username/password -> {"error": {...}}
        err = data.get("error") or {}
        _login["failed_at"] = time.time()
        _login["failure"] = f"GeoMOLG login failed: {err.get('message') or 'no token in the answer'}"
        raise RuntimeError(_login["failure"])
    _login["token"] = data["token"]
    # "expires" = milliseconds since 1970; if it is missing, trust the minutes we asked for
    _login["expires"] = data.get("expires", 0) / 1000 or time.time() + TOKEN_MINUTES * 60


def token(renew: bool = False) -> str:
    """The token to send, best source first, falling through when a source is missing or broken:
    1. username/password: our own token, renewed before it ends (or when renew=True);
    2. a ready GEOMOLG_TOKEN from .env (it cannot be refreshed, so it is skipped on a renew retry);
    3. the public viewer token (no account needed), re-fetched when renew=True after a rotated token.
    Returns "" if nothing is configured. Raises the login error only when the login is the one thing set
    and no other source produced a token (so a wrong password gives a clear "login failed" message)."""
    login_error = None
    if username() and os.getenv("GEOMOLG_PASSWORD"):
        try:
            if renew or time.time() > _login["expires"] - RENEW_BEFORE_S:
                _new_token()
            if _login["token"]:
                return _login["token"]
        except (requests.RequestException, RuntimeError) as e:
            login_error = e   # remember it; try the fallbacks below, and re-raise only if none work
    if not renew:   # a ready token cannot be refreshed; on a renew retry it already failed, so skip it
        ready = os.getenv("GEOMOLG_TOKEN", "").strip()
        if ready:
            return ready
    public = public_token(force=renew)
    if public:
        return public
    if login_error is not None:
        raise login_error
    return ""


def layer_info(key: str) -> dict:
    """What the answer needs to know about a layer (names, geometry, coverage, source)."""
    row = LAYERS[key]
    return {"layer": key, "name_ar": row["name_ar"], "name_en": row["name_en"], "geometry": row["geometry"],
            "coverage": row["coverage"], "source_title": SOURCE_TITLE, "source_url": SOURCE_URL}


def list_layers() -> dict:
    """All catalogue layers and whether we can reach them (a login or a token is set)."""
    return {"status": "ok" if has_access() else "not_available", "access": has_access(),
            "layers": [{**layer_info(k), "use_for": LAYERS[k]["use_for"],
                        "openstreetmap_has_it": LAYERS[k]["osm_has"]} for k in LAYERS]}


# ------------------------------------------------------------------ one ArcGIS request
def _query(key: str, params: dict) -> dict:
    """GET .../<service>/MapServer/<layer>/query. Raises RuntimeError if ArcGIS sends back an error.
    If the first token is refused (498/499 in the answer, an HTTP error, or an unparseable body) and a
    fresh token can be had (our login, or the public token), we try once more with a new token. A bad
    token can come back either as {"error": 498} or as an empty body, so both trigger the retry."""
    row = LAYERS[key]
    url = f"{BASE_URL}/{row['service']}/MapServer/{row['layer_id']}/query"
    headers = {**HEADERS, "Referer": referer()}
    data = {}
    for attempt in (1, 2):
        try:
            r = requests.get(url, params={**params, "token": token(renew=attempt == 2)}, headers=headers,
                             timeout=TIMEOUT_S)
            r.raise_for_status()
            data = r.json()
        except (requests.RequestException, ValueError):
            if attempt == 1 and token_is_renewable():
                continue   # a bad answer on the first try: get a fresh token and retry once
            raise
        code = (data.get("error") or {}).get("code")
        if code not in TOKEN_ERRORS or not token_is_renewable() or attempt == 2:
            break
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


# ------------------------------------------------------------------ Esri JSON -> GeoJSON geometry
# Most layers answer f=geojson directly. A few (e.g. the master-plan land-use layer, which is a joined
# layer) reject GeoJSON with HTTP 400 but answer f=json (Esri JSON); we convert that geometry ourselves.
def _ring_is_clockwise(ring: list) -> bool:
    """Esri marks a polygon's OUTER rings clockwise and its holes counter-clockwise. Shoelace sum > 0 =
    clockwise (with x east, y north)."""
    s = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        s += (x2 - x1) * (y2 + y1)
    return s > 0


def _point_in_ring(point: list, ring: list) -> bool:
    """Ray-casting: is point inside ring? Used to attach a hole to the outer ring that contains it."""
    x, y = point[0], point[1]
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _rings_to_geojson(rings: list) -> dict:
    """Esri polygon rings -> GeoJSON Polygon/MultiPolygon. Outer rings (clockwise) each start a polygon;
    every hole (counter-clockwise) joins the outer ring that contains it."""
    rings = [r for r in rings if len(r) >= 4]
    polygons = [[r] for r in rings if _ring_is_clockwise(r)]   # each outer ring + (later) its holes
    holes = [r for r in rings if not _ring_is_clockwise(r)]
    if not polygons:                       # no clockwise ring recognised: treat every ring as its own polygon
        return {"type": "MultiPolygon" if len(rings) > 1 else "Polygon",
                "coordinates": [[r] for r in rings] if len(rings) > 1 else [rings[0]]} if rings else None
    for hole in holes:
        for poly in polygons:
            if _point_in_ring(hole[0], poly[0]):
                poly.append(hole)
                break
        else:
            polygons.append([hole])        # orphan hole: best effort, keep it as its own polygon
    if len(polygons) == 1:
        return {"type": "Polygon", "coordinates": polygons[0]}
    return {"type": "MultiPolygon", "coordinates": polygons}


def esri_to_geojson(geom: dict | None) -> dict | None:
    """One Esri JSON geometry -> a GeoJSON geometry dict (point, polyline or polygon). None stays None."""
    if not geom:
        return None
    if "rings" in geom:
        return _rings_to_geojson(geom["rings"])
    if "paths" in geom:
        paths = geom["paths"]
        return {"type": "LineString", "coordinates": paths[0]} if len(paths) == 1 else \
               {"type": "MultiLineString", "coordinates": paths}
    if "x" in geom and "y" in geom:
        return {"type": "Point", "coordinates": [geom["x"], geom["y"]]}
    if "points" in geom:
        return {"type": "MultiPoint", "coordinates": geom["points"]}
    return None


# ------------------------------------------------------------------ what is at a point
def at_point(lat: float, lon: float, keys: list[str] | None = None) -> dict:
    """What is at a point (every catalogue layer with point_fields). Tries the live GeoMOLG service first;
    if it is unavailable and the master-plan layer was asked for, falls back to the local snapshot
    (arcgis_server/fallback.py), which gives the master-plan zone but not its building rules."""
    result = _live_at_point(lat, lon, keys)
    if result.get("status") == "ok":
        return result
    if keys is None or "landuse" in keys:   # the only layer with an offline copy
        from arcgis_server import fallback
        snapshot = fallback.landuse_at_point(lat, lon)
        if snapshot is not None:
            return snapshot
    return result


def _live_at_point(lat: float, lon: float, keys: list[str] | None = None) -> dict:
    """The attributes of every catalogue layer (with point_fields) at a point.
    -> {"status": "ok", "layers": [{"layer", "name_ar", "name_en", "found", "features": [...]}, ...]}"""
    if not has_access():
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
    """Every feature of one layer in a box. Tries the live GeoMOLG service first; if it is unavailable and
    the layer has a local snapshot (only the master-plan "landuse" layer does, loaded by
    scripts/load_master_plan.py), falls back to that snapshot so master-plan answers keep working."""
    result = _live_features_in_box(key, bbox)
    if result.get("status") == "ok" or key != "landuse":
        return result
    from arcgis_server import fallback
    snapshot = fallback.landuse_in_box(bbox)
    return snapshot if snapshot is not None else result


def _live_features_in_box(key: str, bbox: tuple) -> dict:
    """Every feature of one layer touching bbox = (min_lat, min_lon, max_lat, max_lon), as GeoJSON features
    in lon/lat with properties {"category", "category_en", "name"} (the layer's fields in layers.csv).
    -> {"status": "ok", "layer": {...}, "features": [...], "count", "truncated", "source"}"""
    if key not in LAYERS:
        return {"status": "unknown_layer", "known_layers": list(LAYERS)}
    if not has_access():
        return NO_TOKEN
    cache_key = (key, tuple(round(v, 3) for v in bbox))
    saved = _cache.get(cache_key)
    if saved and time.time() - saved[0] < CACHE_SECONDS:
        return {**saved[1], "source": "saved GeoMOLG download (less than a day old)"}
    row = LAYERS[key]
    fields = {"category": row["category_field"], "category_en": row["category_en_field"], "name": row["name_field"]}
    base = {"geometry": f"{bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]}", "geometryType": "esriGeometryEnvelope",
            "inSR": 4326, "outSR": 4326, "spatialRel": "esriSpatialRelIntersects", "returnGeometry": "true",
            "outFields": ",".join(f for f in fields.values() if f) or "*", "geometryPrecision": 6,
            "resultRecordCount": PAGE_SIZE}

    def download(fmt: str):
        """One full, paged download of the layer in GeoJSON ("geojson") or Esri JSON ("json").
        Returns (raw features, truncated). GeoJSON features carry GeoJSON geometry + "properties";
        Esri JSON carries Esri geometry + "attributes" (converted below)."""
        collected, truncated, first_of_last_page = [], False, None
        while True:
            data = _query(key, {**base, "f": fmt, "resultOffset": len(collected)})
            page = data.get("features", [])
            if not page or json.dumps(page[0]) == first_of_last_page:   # no more, or paging not supported
                break
            first_of_last_page = json.dumps(page[0])
            collected += page
            if len(collected) >= MAX_FEATURES:
                truncated = True
                break
            # ArcGIS says when it held features back (its page limit can be below PAGE_SIZE)
            more = data.get("exceededTransferLimit") or (data.get("properties") or {}).get("exceededTransferLimit")
            if not more and len(page) < PAGE_SIZE:
                break
        return collected, truncated

    fmt = "geojson"
    try:
        features, truncated = download(fmt)
    except RuntimeError as e:
        if "ArcGIS error 400" not in str(e):   # not the "GeoJSON unsupported" case: a real failure
            return {**DOWN, "error": str(e)[:200]}
        fmt = "json"                            # some joined layers reject GeoJSON; Esri JSON works, we convert
        try:
            features, truncated = download(fmt)
        except (requests.RequestException, RuntimeError, ValueError) as e2:
            return {**DOWN, "error": str(e2)[:200]}
    except (requests.RequestException, ValueError) as e:
        return {**DOWN, "error": str(e)[:200]}

    def geom_of(f):   # GeoJSON geometry straight through; Esri geometry converted
        return f.get("geometry") if fmt == "geojson" else esri_to_geojson(f.get("geometry"))

    def props_of(f):
        return (f.get("properties") if fmt == "geojson" else f.get("attributes")) or {}

    out = [{"type": "Feature", "geometry": geom_of(f),
            "properties": {name: props_of(f).get(field) for name, field in fields.items() if field}}
           for f in features if geom_of(f)]
    result = {"status": "ok", "layer": layer_info(key), "features": out[:MAX_FEATURES], "count": len(out),
              "truncated": truncated, "source": f"GeoMOLG, downloaded {time.strftime('%Y-%m-%d')}"}
    if len(_cache) >= 30:   # keep memory small: forget the oldest download
        _cache.pop(min(_cache, key=lambda k: _cache[k][0]))
    _cache[cache_key] = (time.time(), result)
    return result
