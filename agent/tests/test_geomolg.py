"""GeoMOLG (official Ministry of Local Government layers): the ArcGIS client with a FAKE server (no internet,
no token needed), the PostGIS summary per class with shapes whose answers we know, the two agent tools, and
built_up switching to GeoMOLG buildings when OpenStreetMap cannot answer."""
import csv
import json
import typing
from pathlib import Path

import pytest

from agent import built_data
from agent import tools as T
from agent.mcp_hub import MCPHub
from agent.session import Session
from arcgis_server import geomolg
from geo import helpers as h

ROOT = Path(__file__).resolve().parent.parent.parent
AREA = h.box(35.200, 31.900, 35.210, 31.910)   # about 950 m x 1,110 m in Ramallah


@pytest.fixture(autouse=True, scope="module")
def _empty_master_plan_snapshot():
    """These tests assume NO local master-plan snapshot (so "service closed" still means not_available);
    the snapshot fallback has its own test. Empty the master_plan table for the module and put it back
    afterwards, so a developer's loaded snapshot (scripts/load_master_plan.py) is not lost. If the
    database is not running, do nothing (the fallback then reports no snapshot anyway)."""
    try:
        from geo import db
        db.query("CREATE TEMP TABLE _mp_backup AS TABLE master_plan")
        db.query("TRUNCATE master_plan")
    except Exception:
        yield
        return
    yield
    db.query("TRUNCATE master_plan")
    db.query("INSERT INTO master_plan SELECT * FROM _mp_backup")
    db.query("DROP TABLE _mp_backup")


def feature(geom: dict, category: str, category_en: str = "", name: str = "") -> dict:
    return {"type": "Feature", "geometry": geom,
            "properties": {"category": category, "category_en": category_en, "name": name}}


def point(lon: float, lat: float) -> dict:
    return {"type": "Point", "coordinates": [lon, lat]}


class FakeResponse:
    def __init__(self, data: dict):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv("GEOMOLG_TOKEN", "test-token")
    geomolg._cache.clear()
    yield
    geomolg._cache.clear()


# ------------------------------------------------------------------ catalogue
def test_catalogue_matches_the_tools_and_the_layer_list():
    keys = set(geomolg.LAYERS)
    assert set(typing.get_args(T.GeomolgLayer)) == keys
    point_keys = {k for k, row in geomolg.LAYERS.items() if row["point_fields"]}
    assert set(typing.get_args(T.GeomolgPointLayer)) == point_keys
    for row in geomolg.LAYERS.values():
        assert row["geometry"] in h.GEOMETRY_DIM and row["category_field"] and row["name_ar"] and row["name_en"]
    # the model's list of all layers (PCBS list_layers) names every GeoMOLG layer
    with (ROOT / "pcbs_server" / "data" / "layer_catalogue.csv").open(encoding="utf-8") as f:
        listed = {r["layer_id"] for r in csv.DictReader(f)}
    assert {f"geomolg_{k}" for k in keys} <= listed


# ------------------------------------------------------------------ client (fake ArcGIS server)
def test_no_token_means_not_available(monkeypatch):
    monkeypatch.setenv("GEOMOLG_TOKEN", "")
    assert geomolg.at_point(31.9, 35.2)["status"] == "not_available"
    assert geomolg.features_in_box("abc_areas", (31.9, 35.2, 31.91, 35.21))["status"] == "not_available"
    assert geomolg.list_layers()["access"] is False


def test_at_point_sends_the_token_and_cleans_the_fields(token, monkeypatch):
    calls = []

    def fake_get(url, params, headers, timeout):
        calls.append((url, params))
        if "UrbanMasterPlans" in url:
            return FakeResponse({"features": [{"attributes": {
                "A1_1_UMPs_Approved_03.LandUse_Arabic": "سكن ب", "Regulations_02.عدد_الطوابق": 4,
                "Regulations_02.الارتداد_الامامي_بالمتر": None}}]})
        return FakeResponse({"features": []})

    monkeypatch.setattr(geomolg.requests, "get", fake_get)
    res = geomolg.at_point(31.905, 35.205, ["landuse", "abc_areas"])
    assert res["status"] == "ok"
    landuse, abc = res["layers"]
    assert landuse["found"] and landuse["features"] == [{"LandUse Arabic": "سكن ب", "عدد الطوابق": 4}]
    assert abc["found"] is False
    url, params = calls[0]
    assert url.endswith("/UrbanMasterPlans_Approved_03/MapServer/4/query")
    assert params["token"] == "test-token" and params["geometry"] == "35.205,31.905"


@pytest.fixture
def login(monkeypatch):
    """A username/password in .env and a fake token service that counts the logins."""
    monkeypatch.setenv("GEOMOLG_USERNAME", "student")
    monkeypatch.setenv("GEOMOLG_PASSWORD", "secret")
    monkeypatch.setitem(geomolg._login, "token", "")
    monkeypatch.setitem(geomolg._login, "expires", 0.0)
    monkeypatch.setitem(geomolg._login, "failed_at", 0.0)
    geomolg._cache.clear()
    logins = []

    def fake_post(url, data, headers, timeout):
        logins.append(data)
        assert url.endswith("/adaptor/tokens/generateToken") and headers["Referer"] == data["referer"]
        if data["password"] != "secret":
            return FakeResponse({"error": {"code": 400, "message": "Invalid username or password."}})
        return FakeResponse({"token": f"token-{len(logins)}", "expires": (geomolg.time.time() + 3600) * 1000})

    monkeypatch.setattr(geomolg.requests, "post", fake_post)
    return logins


def test_login_gets_a_token_once_and_sends_the_referer(login, monkeypatch):
    sent = []

    def fake_get(url, params, headers, timeout):
        sent.append((params["token"], headers["Referer"]))
        return FakeResponse({"features": []})

    monkeypatch.setattr(geomolg.requests, "get", fake_get)
    assert geomolg.has_access() and geomolg.list_layers()["access"] is True
    assert geomolg.at_point(31.905, 35.205, ["landuse", "abc_areas"])["status"] == "ok"
    assert len(login) == 1 and login[0]["client"] == "referer"   # one login, reused for both layers
    assert sent == [("token-1", geomolg.referer())] * 2


def test_refused_token_is_renewed_once(login, monkeypatch):
    def fake_get(url, params, headers, timeout):
        if params["token"] == "token-1":   # the first token has expired on the server
            return FakeResponse({"error": {"code": 498, "message": "Invalid Token"}})
        return FakeResponse({"features": [{"attributes": {"LandClassificationValue_English": "Area C"}}]})

    monkeypatch.setattr(geomolg.requests, "get", fake_get)
    res = geomolg.at_point(31.905, 35.205, ["abc_areas"])
    assert res["status"] == "ok" and res["layers"][0]["found"] and len(login) == 2


def test_wrong_password_is_a_clear_not_available(login, monkeypatch):
    monkeypatch.setenv("GEOMOLG_PASSWORD", "wrong")
    monkeypatch.setattr(geomolg.requests, "get", lambda *a, **k: pytest.fail("no query without a token"))
    res = geomolg.features_in_box("abc_areas", (31.9, 35.2, 31.91, 35.21))
    assert res["status"] == "not_available" and "login failed" in res["error"]
    assert "wrong" not in json.dumps(res)   # the password never appears in an answer
    # every layer at a point fails too, but the wrong password is sent only once (the account could lock)
    assert geomolg.at_point(31.905, 35.205)["status"] == "not_available"
    assert len(login) == 1


def test_features_in_box_pages_maps_fields_and_is_saved(token, monkeypatch):
    calls = []

    def fake_get(url, params, headers, timeout):
        calls.append(params["resultOffset"])
        if params["resultOffset"] == 0:   # the server holds features back: ask for the next page
            return FakeResponse({"exceededTransferLimit": True, "features": [
                {"geometry": point(35.201, 31.901), "properties": {"TYPE": "خربة",
                                                                   "CulturalHeritageSiteName_Arabic": "خربة 1"}}]})
        if params["resultOffset"] == 1:
            return FakeResponse({"features": [
                {"geometry": point(35.202, 31.902), "properties": {"TYPE": "تل",
                                                                   "CulturalHeritageSiteName_Arabic": "تل 2"}}]})
        return FakeResponse({"features": []})

    monkeypatch.setattr(geomolg.requests, "get", fake_get)
    res = geomolg.features_in_box("archaeology", (31.9, 35.2, 31.91, 35.21))
    assert res["status"] == "ok" and res["count"] == 2 and not res["truncated"]
    assert res["features"][0]["properties"] == {"category": "خربة", "name": "خربة 1"}
    assert calls == [0, 1]
    again = geomolg.features_in_box("archaeology", (31.9, 35.2, 31.91, 35.21))   # saved: no new request
    assert again["count"] == 2 and calls == [0, 1] and "saved" in again["source"]


def test_arcgis_error_means_not_available(token, monkeypatch):
    monkeypatch.setattr(geomolg.requests, "get",
                        lambda *a, **k: FakeResponse({"error": {"code": 498, "message": "Invalid Token"}}))
    res = geomolg.features_in_box("abc_areas", (31.9, 35.2, 31.91, 35.21))
    assert res["status"] == "not_available" and "498" in res["error"]
    assert geomolg.at_point(31.9, 35.2)["status"] == "not_available"


# ------------------------------------------------------------------ PostGIS summary per class
ZONES = [feature(h.box(35.200, 31.900, 35.205, 31.910), "سكن أ", "Residential A"),    # left half of AREA
         feature(h.box(35.205, 31.900, 35.215, 31.905), "تجاري", "Commercial"),       # a quarter is inside
         feature(h.box(35.300, 31.950, 35.310, 31.960), "زراعي", "Agricultural")]     # far away


def test_polygons_dunams_and_percent_per_class(postgis):
    s = h.summarise_layer(AREA, ZONES, "polygon")
    by = {c["category"]: c for c in s["classes"]}
    assert set(by) == {"سكن أ", "تجاري"}                         # the far zone is not in the area
    assert s["classes"][0]["category"] == "سكن أ"                 # biggest first
    assert abs(by["سكن أ"]["percent"] - 50) < 1 and abs(by["تجاري"]["percent"] - 25) < 1
    assert abs(by["سكن أ"]["dunams"] - s["area_dunams"] / 2) < 15
    assert abs(s["covered_percent"] - 75) < 1
    assert by["سكن أ"]["category_en"] == "Residential A"
    assert len(s["map"]["features"]) == 2 and {f["properties"]["class_index"] for f in s["map"]["features"]} == {0, 1}


def test_points_are_counted_per_class(postgis):
    sites = [feature(point(35.201, 31.901), "تل", name="تل 1"), feature(point(35.202, 31.902), "تل", name="تل 2"),
             feature(point(35.203, 31.903), "خربة", name="خربة"), feature(point(35.30, 31.95), "تل", name="بعيد")]
    s = h.summarise_layer(AREA, sites, "point")
    assert [(c["category"], c["count"]) for c in s["classes"]] == [("تل", 2), ("خربة", 1)]
    assert s["count"] == 3 and len(s["map"]["features"]) == 3
    assert {f["properties"]["name"] for f in s["map"]["features"]} == {"تل 1", "تل 2", "خربة"}


def test_nothing_inside(postgis):
    s = h.summarise_layer(AREA, ZONES[2:], "polygon")
    assert s["classes"] == [] and s["count"] == 0 and s["covered_percent"] == 0


# ------------------------------------------------------------------ agent tools
@pytest.fixture(scope="module")
def hub():
    return MCPHub(disabled={"osm"})


def fake_box(features_by_layer: dict):
    def fake(key, bbox):
        return {"status": "ok", "layer": geomolg.layer_info(key), "features": features_by_layer.get(key, []),
                "count": len(features_by_layer.get(key, [])), "truncated": False,
                "source": "fake GeoMOLG (downloaded 2026-12-10)"}
    return fake


def tool(hub, S, name):
    return {t.name: t for t in T.build_local_tools(hub, S)}[name]


def test_geomolg_in_area_fills_table_map_and_log(postgis, hub, monkeypatch):
    monkeypatch.setattr(geomolg, "features_in_box", fake_box({"abc_areas": ZONES[:2]}))
    S = Session()
    S.set_polygon(AREA)
    out = json.loads(hub.run(tool(hub, S, "geomolg_in_area").ainvoke({"layer": "abc_areas"})))
    assert out["status"] == "ok" and "GeoMOLG" in out["note"]
    assert [c["category"] for c in out["classes"]] == ["سكن أ", "تجاري"]
    assert S.view["table"]["kind"] == "geomolg" and S.view["table"]["layer"] == "abc_areas"
    official = [l for l in S.view["layers"] if l["kind"] == "geomolg"]
    assert len(official) == 1 and official[0]["geometry"] == "polygon"
    steps = [(e["server"], e["tool"]) for e in S.log.entries]
    assert ("arcgis", "query features (GeoMOLG)") in steps and ("helpers", "summarise_layer") in steps


def test_geomolg_without_access_gives_a_clear_message(postgis, hub, monkeypatch):
    monkeypatch.setenv("GEOMOLG_TOKEN", "")
    S = Session()
    S.set_polygon(AREA)
    out = json.loads(hub.run(tool(hub, S, "geomolg_in_area").ainvoke({"layer": "landuse"})))
    assert out["status"] == "not_available" and "GEOMOLG_TOKEN" in out["reason"]
    # at a point: the real arcgis MCP server (it has no token in the tests) says the same
    S.set_point(31.905, 35.205, 300)
    out = json.loads(hub.run(tool(hub, S, "geomolg_at_point").ainvoke({})))
    assert out["status"] == "not_available"


def test_master_plan_snapshot_is_used_when_geomolg_is_closed(postgis, monkeypatch):
    """When the live GeoMOLG service is unavailable, the master-plan layer ("landuse") is answered from
    the local snapshot (scripts/load_master_plan.py); layers with no snapshot still say not_available."""
    monkeypatch.setenv("GEOMOLG_TOKEN", "")              # no live access (public fallback is off in tests)
    from arcgis_server import geomolg as g
    from geo import db
    zone = h.box(10.00, 10.00, 10.02, 10.02)             # far from real data: the box holds only this row
    db.query("INSERT INTO master_plan (landuse, community, geom) "
             "VALUES ('سكن ب', 'اختبار', ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%(g)s), 4326)))",
             {"g": json.dumps(zone)})
    try:
        bbox = (10.00, 10.00, 10.02, 10.02)              # (min_lat, min_lon, max_lat, max_lon)
        box = g.features_in_box("landuse", bbox)
        assert box["status"] == "ok" and box["count"] == 1
        assert box["features"][0]["properties"]["category"] == "سكن ب"
        assert "محلية" in box["source"]                  # marked as the local snapshot, not the live service
        pt = g.at_point(10.01, 10.01, ["landuse"])
        assert pt["status"] == "ok" and pt["layers"][0]["found"]
        assert g.features_in_box("abc_areas", bbox)["status"] == "not_available"   # no snapshot for abc
    finally:
        db.query("DELETE FROM master_plan WHERE community = 'اختبار'")


def test_geomolg_at_point_table(postgis, hub, monkeypatch):
    async def fake_acall(server, name, args):
        assert (server, name) == ("arcgis", "geomolg_at_point") and args["lat"] == 31.905
        return {"status": "ok", "layers": [
            {"layer": "landuse", "name_ar": "استعمالات", "name_en": "Land use", "found": True,
             "features": [{"LandUse Arabic": "سكن ب", "عدد الطوابق": 4}]},
            {"layer": "abc_areas", "name_ar": "مناطق", "name_en": "Areas", "found": False, "features": []}]}

    monkeypatch.setattr(hub, "acall", fake_acall)
    S = Session()
    S.set_point(31.905, 35.205, 300)
    out = json.loads(hub.run(tool(hub, S, "geomolg_at_point").ainvoke({"layers": ["landuse", "abc_areas"]})))
    assert out["status"] == "ok" and out["point"] == "the clicked point"
    table = S.view["table"]
    assert table["kind"] == "geomolg_point"
    assert [(r["field"], r["value"]) for r in table["rows"]] == [("LandUse Arabic", "سكن ب"), ("عدد الطوابق", 4)]


BUILDINGS = [feature(h.box(35.2040, 31.9040, 35.2050, 31.9050), "مبنى", "Building"),
             feature(h.box(35.2060, 31.9060, 35.2061, 31.9061), "مبنى", "Building")]


def test_built_up_uses_geomolg_when_osm_is_off(postgis, hub, monkeypatch):
    monkeypatch.setattr(geomolg, "features_in_box", fake_box({"buildings": BUILDINGS}))
    S = Session()
    S.set_polygon(AREA)
    assert hub.status["osm"] == "disabled"
    out = json.loads(hub.run(tool(hub, S, "built_up").ainvoke({})))
    assert out["status"] == "ok" and out["building_count"] == 2 and out["building_source"].startswith("GeoMOLG")
    assert {r["indicator"] for r in S.view["table"]["rows"]} >= {"geomolg_building_count", "geomolg_footprint_dunams"}


def test_built_up_uses_geomolg_when_osm_has_no_buildings(postgis, hub, monkeypatch):
    async def empty_osm(kind, bbox):   # a download with nothing in it
        return f"{kind}:test-empty", "fake OSM (downloaded 2026-12-10)"

    monkeypatch.setattr(built_data, "get_features", empty_osm)
    monkeypatch.setattr(geomolg, "features_in_box", fake_box({"buildings": BUILDINGS}))
    monkeypatch.setitem(hub.status, "osm", "ok")
    S = Session()
    S.set_polygon(AREA)
    out = json.loads(hub.run(tool(hub, S, "built_up").ainvoke({})))
    assert out["building_count"] == 2 and "no mapped buildings" in out["building_source"]
    assert out["road_km"] == 0                                    # roads still from OpenStreetMap
    assert any(l["kind"] == "geomolg" for l in S.view["layers"])


def test_built_up_keeps_osm_when_it_has_buildings(postgis, hub, monkeypatch):
    from geo.tests.test_built_up import remove_fixture, save_fixture
    keys = dict(zip(("buildings", "roads"), save_fixture()))

    async def fake_osm(kind, bbox):
        return keys[kind], "fake OSM (downloaded 2026-12-10)"

    def must_not_be_called(key, bbox):
        raise AssertionError("GeoMOLG must not be asked when OpenStreetMap has buildings")

    monkeypatch.setattr(built_data, "get_features", fake_osm)
    monkeypatch.setattr(geomolg, "features_in_box", must_not_be_called)
    monkeypatch.setitem(hub.status, "osm", "ok")
    try:
        S = Session()
        S.set_polygon(AREA)
        out = json.loads(hub.run(tool(hub, S, "built_up").ainvoke({})))
    finally:
        remove_fixture()
    assert out["building_source"] == "OpenStreetMap" and out["building_count"] > 0


# ------------------------------------------------------------------ printable answer report
def test_answer_report_shows_the_official_layer_and_its_source():
    from backend import answer_report
    zones = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": z["geometry"], "properties": {"category": z["properties"]["category"],
                                                                      "category_en": z["properties"]["category_en"],
                                                                      "class_index": i}}
        for i, z in enumerate(ZONES[:2])]}
    classes = [{"category": "سكن أ", "category_en": "Residential A", "count": 1, "dunams": 520.1, "percent": 50.0},
               {"category": "تجاري", "category_en": "Commercial", "count": 1, "dunams": 260.0, "percent": 25.0}]
    snap = {"question": "ما استعمالات الأراضي في المنطقة؟", "answer": "نصف المنطقة سكن أ.", "language": "ar",
            "created": "2026-12-10T10:00:00",
            "study_area": {"kind": "polygon", "name": "المنطقة المرسومة", "name_en": "Drawn area", "geometry": AREA,
                           "point": [31.905, 35.205], "radius_m": None, "bbox": [31.90, 35.20, 31.91, 35.21],
                           "approximate": False, "source": "drawn", "locality": None},
            "view": {"layers": [{"kind": "area"}, {"kind": "geomolg", "layer": "landuse", "name_ar": "استعمالات",
                                                   "name_en": "Land use", "geometry": "polygon", "geojson": zones,
                                                   "classes": classes}],
                     "table": {"kind": "geomolg", "layer": "landuse", "geometry": "polygon",
                               "layer_name": {"name_ar": "استعمالات الأراضي", "name_en": "Master-plan land use"},
                               "area": {"name_ar": "المنطقة المرسومة", "name_en": "Drawn area"}, "rows": classes}},
            "tool_log": [{"server": "arcgis", "tool": "query features (GeoMOLG)", "result": "{}"}],
            "locality_report": None}
    arabic, english = answer_report.render_html(snap, "ar"), answer_report.render_html(snap, "en")
    assert "سكن أ" in arabic and "520.1" in arabic and "data:image/png" in arabic
    assert "Residential A" in english and "Master-plan land use – Drawn area" in english
    assert "Ministry of Local Government" in english and "وزارة الحكم المحلي" in arabic    # source line
    point_snap = {**snap, "view": {"layers": [], "table": {"kind": "geomolg_point", "lat": 31.905, "lon": 35.205,
                  "rows": [{"layer": "landuse", "name_ar": "استعمالات", "name_en": "Land use",
                            "field": "عدد الطوابق", "value": 4}]}}}
    assert "عدد الطوابق" in answer_report.render_html(point_snap, "en")
