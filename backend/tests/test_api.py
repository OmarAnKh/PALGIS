"""Tests for the FastAPI backend: real PCBS/Docs/ArcGIS MCP servers, OSM switched off, no Groq key
(so no internet is needed). Endpoints that draw a study area need PostGIS (`postgis` fixture)."""
import pytest
from fastapi.testclient import TestClient

from agent.agent import MESSAGES
from backend import report as report_page
from backend.main import app

A = {"X-Session-Id": "test-session-aaaa"}
B = {"X-Session-Id": "test-session-bbbb"}


@pytest.fixture(scope="module")
def client():
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DISABLE_SERVERS", "osm")
        mp.setenv("BUILD_NETWORKS_ON_START", "0")
        with TestClient(app) as c:
            app.state.agent.api_key = ""   # never call Groq in tests
            yield c


def test_meta_lists_localities_and_servers(client):
    meta = client.get("/api/meta").json()
    codes = [loc["pcbs_code"] for loc in meta["localities"]]
    assert "301810" in codes and meta["servers"]["pcbs"] == "ok" and meta["servers"]["osm"] == "disabled"
    assert set(meta["facility_types"]) == {"schools", "health", "pharmacies", "parks"}


def test_association_catalogue_and_validation(client):
    categories = client.get('/api/associations/categories').json()['categories']
    assert any(c['key'] == 'hairdressers' and c['name_ar'] and c['name_en'] for c in categories)
    body = {'categories': ['cafes', 'hairdressers']}
    assert client.post('/api/associations/analyze', json=body).status_code == 422
    headers = {'X-Session-Id': 'association-no-area'}
    assert client.post('/api/associations/analyze', json=body, headers=headers).status_code == 400
    assert client.post('/api/associations/analyze', json={**body, 'cell_size_m': 0}, headers=headers).status_code == 422


def test_association_endpoint_uses_selected_area(client, monkeypatch):
    from backend.sessions import get_user
    headers = {'X-Session-Id': 'association-selected-area'}
    user = get_user(headers['X-Session-Id'])
    geometry = {'type': 'Polygon', 'coordinates': [[[35.1, 31.9], [35.2, 31.9], [35.2, 32], [35.1, 31.9]]]}
    user.session.study_area = {'kind': 'polygon', 'geometry': geometry, 'name': 'اختبار',
                               'name_en': 'Test', 'point': (31.9, 35.1), 'radius_m': None,
                               'bbox': (31.9, 35.1, 32, 35.2), 'approximate': False, 'source': 'drawn'}
    seen = {}

    def fake(area, **options):
        seen.update(geometry=area, options=options)
        return {'status': 'data_required', 'load_command': 'import'}

    monkeypatch.setattr('backend.main.association.analyze', fake)
    response = client.post('/api/associations/analyze', json={'categories': ['cafes', 'hairdressers'],
                           'target': 'hairdressers'}, headers=headers)
    assert response.status_code == 200
    assert seen['geometry'] == geometry and seen['options']['target'] == 'hairdressers'
    assert response.json()['study_area']['name_en'] == 'Test'


def test_status_lists_servers_database_and_models(client):
    status = client.get("/api/status").json()
    assert status["servers"]["pcbs"] == "ok" and status["servers"]["osm"] == "disabled"
    assert status["database"] == "ok" or status["database"].startswith("error: ")   # works without PostGIS too
    assert status["model"] and status["fallback_model"]


def test_session_header_is_required(client):
    assert client.get("/api/state").status_code == 422
    assert client.get("/api/state", headers={"X-Session-Id": "bad id!"}).status_code == 400


def test_point_area_and_separate_sessions(client, postgis):
    state = client.post("/api/area/point", json={"lat": 31.9038, "lon": 35.2034, "radius_m": 300}, headers=A).json()
    area = state["study_area"]
    assert area["kind"] == "point" and area["radius_m"] == 300 and area["geometry"]["type"] == "Polygon"
    assert area["bbox"][0] < 31.9038 < area["bbox"][2]
    assert client.get("/api/state", headers=B).json()["study_area"] is None   # B has its own conversation
    state = client.post("/api/area/radius", json={"radius_m": 800}, headers=A).json()
    assert state["study_area"]["radius_m"] == 800 and state["default_radius_m"] == 800
    assert client.post("/api/clear", headers=A).json()["study_area"] is None


def test_polygon_must_be_a_polygon(client):
    bad = client.post("/api/area/polygon", json={"geometry": {"type": "Point", "coordinates": [35.2, 31.9]}},
                      headers=A)
    assert bad.status_code == 400


def test_answer_language_follows_the_question(client):
    # (question, interface language, expected reply language)
    for question, ui, expected in (("How many pharmacies?", "ar", "en"), ("كم عدد الصيدليات؟", "en", "ar"),
                                   ("2026?", "ar", "ar"), ("2026?", "en", "en")):
        state = client.post("/api/ask", json={"question": question, "language": ui}, headers=B).json()
        assert state["messages"][-1]["content"] == MESSAGES[expected]["no_key"], question
        assert state["messages"][-1]["language"] == expected
        assert state["messages"][-2] == {"role": "user", "content": question}


def test_report_needs_a_locality(client):
    assert client.post("/api/report", json={"language": "en"}, headers=B).status_code == 400
    assert client.get("/api/report", headers=B).status_code == 404


def test_documents_endpoint(client):
    out = client.get("/api/documents").json()
    assert isinstance(out["documents"], list) and isinstance(out["index_report"], list)


def test_report_html_in_both_languages():
    square = {"type": "Polygon", "coordinates": [[[35.19, 31.89], [35.22, 31.89], [35.22, 31.92],
                                                  [35.19, 31.92], [35.19, 31.89]]]}
    r = {"name": "رام الله", "name_en": "Ramallah", "locality": {"governorate": "رام الله والبيرة"},
         "boundary_source": "OpenStreetMap (Nominatim)", "boundary_approximate": False,
         "population_series": [{"year": 2017, "population": 100, "data_type": "census",
                                "source_title": "SAMPLE", "source_url": "https://example.org"},
                               {"year": 2026, "population": 120, "data_type": "projection",
                                "source_title": "SAMPLE", "source_url": "https://example.org"}],
         "population_latest": {"year": 2026, "population": 120, "data_type": "projection"},
         "population_change": {"from_year": 2017, "to_year": 2026, "percent": 20.0},
         "facility_summary": [{"type": "health", "count": 1, "per_1000": 8.33}],
         "gap_summary": {"distance_m": 1000, "gap_dunams": 10.0, "gap_percent": 5.0, "area_dunams": 200.0},
         "gap_geojson": None, "served_geojson": square, "area_geojson": square,
         "facilities": {"health": [{"name": "عيادة", "name_en": "Clinic", "lat": 31.9, "lon": 35.2,
                                    "distance_m": 120}]},
         "osm_available": True, "recommendations": [{"ar": "توصية", "en": "A recommendation"}]}
    arabic, english = report_page.render_html(r, "ar"), report_page.render_html(r, "en")
    assert 'dir="rtl"' in arabic and "تقرير التجمع: رام الله" in arabic and "توصية" in arabic
    assert 'dir="ltr"' in english and "Locality report: Ramallah" in english and "Clinic" in english
    assert "A recommendation" in english and "SAMPLE data" in english


def test_every_answer_has_its_own_report(client):
    C = {"X-Session-Id": "test-session-cccc"}
    client.post("/api/clear", headers=C)
    first = client.post("/api/ask", json={"question": "How many schools?", "language": "en"}, headers=C).json()
    second = client.post("/api/ask", json={"question": "كم عدد الصيدليات؟", "language": "ar"}, headers=C).json()
    ids = [m["report_id"] for m in second["messages"] if m["role"] == "assistant"]
    assert ids == [0, 1] and first["messages"][-1]["report_id"] == 0
    page = client.get("/api/report/answer/0?lang=en", headers=C)
    assert page.status_code == 200 and "Answer report" in page.text and "How many schools?" in page.text
    assert "data:image/png" in page.text       # a map even when the answer drew nothing
    assert "كم عدد الصيدليات؟" in client.get("/api/report/answer/1?lang=ar", headers=C).text
    assert client.get("/api/report/answer/5", headers=C).status_code == 404
    assert client.get("/api/report/answer/0", headers=A).status_code == 404   # other users cannot see it


def test_ai_report_text_is_kept_and_can_be_rewritten(client, monkeypatch):
    from backend import ai_report
    calls = []

    def fake_write(snap, lang, api_key, text_model):
        calls.append(lang)
        return {"status": "ok", "model": "fake-model", "used_image": True, "removed": 0, "title": "Fake title",
                "summary": f"Summary number {len(calls)}.", "key_findings": [], "map_reading": "",
                "recommendations": [], "data_notes": []}

    monkeypatch.setattr(ai_report, "write_report", fake_write)
    D = {"X-Session-Id": "test-session-dddd"}
    client.post("/api/clear", headers=D)
    client.post("/api/ask", json={"question": "How many schools?", "language": "en"}, headers=D)
    assert "Summary number 1." in client.get("/api/report/answer/0?lang=en", headers=D).text
    assert "Summary number 1." in client.get("/api/report/answer/0?lang=en", headers=D).text   # kept: no new call
    assert "Summary number 2." in client.get("/api/report/answer/0?lang=en&refresh=true", headers=D).text
    assert "Fake title" not in client.get("/api/report/answer/0?lang=en&ai=false", headers=D).text
    assert calls == ["en", "en"]


def test_answer_report_follows_the_question():
    from backend import answer_report
    square = {"type": "Polygon", "coordinates": [[[35.19, 31.89], [35.22, 31.89], [35.22, 31.92],
                                                  [35.19, 31.92], [35.19, 31.89]]]}
    road = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {},
            "geometry": {"type": "LineString", "coordinates": [[35.19, 31.90], [35.22, 31.90]]}}]}
    snap = {"question": "ما طول الطرق في رام الله؟", "answer": "طول الطرق **12.5 كم**.\n- سكني: 8 كم",
            "language": "ar", "created": "2026-12-04T18:30:00",
            "study_area": {"kind": "locality", "name": "رام الله", "name_en": "Ramallah", "geometry": square,
                           "point": [31.905, 35.205], "radius_m": None, "bbox": [31.89, 35.19, 31.92, 35.22],
                           "approximate": False, "source": "OpenStreetMap",
                           "locality": {"governorate": "رام الله والبيرة"}},
            "view": {"layers": [{"kind": "area"}, {"kind": "roads", "geojson": road}],
                     "table": {"kind": "built_up", "area": {"name_ar": "رام الله", "name_en": "Ramallah"},
                               "rows": [{"indicator": "road_km", "value": 12.5},
                                        {"indicator": "road_class", "road_class": "residential", "value": 8}]}},
            "tool_log": [{"server": "osm", "tool": "overpass roads", "result": "source: PostGIS"}],
            "locality_report": None}
    arabic, english = answer_report.render_html(snap, "ar"), answer_report.render_html(snap, "en")
    assert 'dir="rtl"' in arabic and "تقرير نتيجة سؤال" in arabic and "ما طول الطرق" in arabic
    assert "<b>12.5 كم</b>" in arabic and "<li>سكني: 8 كم</li>" in arabic        # Markdown kept
    assert "طرق – سكني (كم)" in arabic and "data:image/png" in arabic              # table + map image
    assert "Roads – residential (km)" in english and "Mapped roads, total (km)" in english
    assert "OpenStreetMap contributors" in english                                  # OSM credit


def test_report_map_only_from_this_answer():
    """A follow-up that draws nothing keeps the old map on screen, but its report must not show it."""
    from backend.main import save_snapshot
    from backend.sessions import UserState
    user = UserState()
    old_map = {"layers": [{"kind": "gap", "geojson": None}], "table": None}
    save_snapshot(user, "gap?", {"answer": "a", "view": old_map, "tool_log": [], "new_map": True})
    save_snapshot(user, "population?", {"answer": "b", "view": old_map, "tool_log": [], "new_map": False})
    assert user.answer_reports[0]["view"]["layers"] == old_map["layers"]
    assert user.answer_reports[1]["view"]["layers"] == []          # the old gap map is not copied
    assert old_map["layers"]                                        # the app's own view is untouched


def test_route_points_are_kept_and_cleared(client):
    state = client.post("/api/route/points", json={"start": [31.9038, 35.2034], "end": [31.9043, 35.2121]},
                        headers=A).json()
    assert state["route_points"] == {"start": [31.9038, 35.2034], "end": [31.9043, 35.2121]}
    assert state["study_area"] is None or state["study_area"]["kind"] != "route"   # the study area is not changed
    state = client.post("/api/route/points", json={"start": [31.9, 35.2]}, headers=A).json()
    assert state["route_points"] == {"start": [31.9, 35.2]}                          # B removed
    assert client.post("/api/clear", headers=A).json()["route_points"] == {}


def test_a_normal_click_forgets_old_route_points(client, postgis):
    client.post("/api/route/points", json={"start": [31.9038, 35.2034], "end": [31.9043, 35.2121]}, headers=A)
    state = client.post("/api/area/point", json={"lat": 31.91, "lon": 35.21}, headers=A).json()
    assert state["route_points"] == {} and state["study_area"]["kind"] == "point"
