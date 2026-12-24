"""The site_finder tool, the re-rank endpoint and the report section, with a fake analysis (no database for the
rules, no LLM). Geometry measurements are replaced too: geo/tests/test_site_selection.py tests the scoring."""
import asyncio
import json

import pytest

from agent.session import Session
from agent.tools import build_local_tools
from backend import answer_report
from geo import association, site_selection

SQUARE = {"type": "Polygon", "coordinates": [[[35.20, 31.90], [35.21, 31.90], [35.21, 31.91], [35.20, 31.90]]]}


def analysis(rules=True, size=500):
    rule = {"antecedent": ["schools"], "consequent": "cafes", "support": .1, "confidence": .8, "lift": 2,
            "count": 12, "antecedent_count": 15, "consequent_count": 20, "leverage": .05, "times_chance": 1.3,
            "area_count": 1}
    match = [{"rule_index": 0, "antecedent_weight": 0.5, "strength": 0.4}]
    return {"status": "ok", "radius_m": size, "rules": [rule] if rules else [],
            "snapshot": {"id": 1, "downloaded_at": "2026-12-17 10:00:00+00"},
            "category_counts": {"cafes": 3}, "sample_spacing_m": 100,
            "points": [{"id": "node/1", "lat": 31.9, "lon": 35.2, "own": ["schools"], "near": {},
                        "weights": {"schools": 1}, "x": 0, "y": 0}],
            "candidates": [{"id": "0:0", "lat": 31.9, "lon": 35.2, "x": 0, "y": 0, "nearest_target_m": 900,
                            "matches": match},
                           {"id": "5:5", "lat": 31.95, "lon": 35.25, "x": 5000, "y": 5000, "nearest_target_m": 100,
                            "matches": match}] if rules else []}


@pytest.fixture
def session(monkeypatch):
    S = Session()
    S.study_area = {"kind": "polygon", "geometry": SQUARE, "name": "اختبار", "name_en": "Test", "locality": None,
                    "point": (31.905, 35.205), "bbox": (31.9, 35.2, 31.91, 35.21), "approximate": False,
                    "source": "drawn", "radius_m": None}
    monkeypatch.setattr("agent.tools.palestine.region_of", lambda *args: "WB")
    monkeypatch.setattr("agent.tools.built_data.saved", lambda kind, bbox, days: None)   # nothing loaded
    monkeypatch.setattr("agent.tools.geomolg.features_in_box", lambda key, bbox: {"status": "not_available"})
    monkeypatch.setattr(site_selection, "measure", lambda cells, *a: {
        "0:0": {"area_m2": 250000, "competitor_m": 900, "road_m": None, "building_m2": None, "lat": 31.9, "lon": 35.2,
                "street": "شارع الإرسال", "street_en": "Al-Irsal"},
        "5:5": {"area_m2": 250000, "competitor_m": 100, "road_m": None, "building_m2": None, "lat": 31.95,
                "lon": 35.25, "street": None, "street_en": None}})
    monkeypatch.setattr(site_selection, "competitors_in", lambda *a: [{"name": "x", "name_en": "", "lat": 1, "lon": 2}])
    return S


def run(S, **args):
    tool = next(t for t in build_local_tools(None, S) if t.name == "site_finder")
    return json.loads(asyncio.run(tool.ainvoke({"business": "cafes", **args})))


def test_ranks_eligible_points_and_fills_the_view(session, monkeypatch):
    monkeypatch.setattr(association, "analyze", lambda *a, **k: analysis())
    result = run(session)
    assert result["status"] == "ok" and [r["rank"] for r in result["top"]] == [1, 2]
    assert result["top"][0]["street"] == "شارع الإرسال"          # farther from competitors ranks first
    assert result["dropped_criteria"] == {"roads": "not_loaded", "buildings": "not_loaded",
                                          "zoning": "geomolg_unavailable"}
    assert result["weights_used"]["zoning"] == 0 and sum(result["weights_used"].values()) == pytest.approx(1)
    view = session.view
    assert view["site"]["weights_source"] == "preset" and view["table"]["kind"] == "site"
    assert any(layer["kind"] == "site" for layer in view["layers"]) and view["association"]["status"] == "ok"
    assert "near" not in view["association"]["points"][0]                 # compact data for the browser
    assert list(session.site_points.values())[0][0]["id"] in ("0:0", "5:5")   # all points stay on the server
    assert "cells" not in view["site"] and "points" not in view["site"]
    assert result["top"][0]["times_chance"] == 1.3 and result["top"][0]["rule_within_m"] == 100
    assert session.log.entries[-1]["tool"] == "site_finder"


def test_retries_with_a_bigger_radius_when_no_rule(session, monkeypatch):
    sizes = []

    def fake(geometry, categories, size, target=None):
        sizes.append(size)
        return analysis(rules=size == 1000, size=size)
    monkeypatch.setattr(association, "analyze", fake)
    result = run(session)
    assert sizes == [500, 1000] and result["retried_from_radius_m"] == 500 and result["radius_m"] == 1000


def test_no_rules_means_no_ranking(session, monkeypatch):
    monkeypatch.setattr(association, "analyze", lambda *a, **k: analysis(rules=False))
    result = run(session)
    assert result["status"] == "no_rules" and "site" not in session.view


def test_unknown_business_and_no_area():
    assert run(Session(), business="cafes")["status"] == "need_study_area"
    S = Session()
    S.study_area = {"geometry": SQUARE}
    assert run(S, business="spaceships")["status"] == "unknown_business"
    assert run(S, business="schools")["status"] == "public_facility"     # coverage_gap answers that


def test_rerank_endpoint_and_report(session, monkeypatch):
    from fastapi.testclient import TestClient
    from backend.main import app, save_snapshot
    from backend.sessions import get_user
    monkeypatch.setattr(association, "analyze", lambda *a, **k: analysis())
    monkeypatch.setenv("DISABLE_SERVERS", "osm,pcbs,docs,arcgis")
    monkeypatch.setenv("BUILD_NETWORKS_ON_START", "0")
    run(session)
    headers = {"X-Session-Id": "site-finder-rerank"}
    user = get_user(headers["X-Session-Id"])
    user.session = session
    save_snapshot(user, "أين أفتح مقهى؟", {"answer": "...", "view": session.view, "tool_log": [], "new_map": True})
    with TestClient(app) as client:
        weights = {"rules": 0, "competition": 0, "roads": 0, "zoning": 0, "buildings": 0}
        state = client.post("/api/site/rerank", json={"weights": {**weights, "rules": 100}}, headers=headers).json()
        site = state["view"]["site"]
        assert site["weights_source"] == "user" and site["effective_weights"]["rules"] == 1
        assert user.answer_reports[-1]["view"]["site"]["weights_source"] == "user"   # the report follows
        assert client.post("/api/site/rerank", json={"weights": {"bad": 1}}, headers=headers).status_code == 422
        empty = client.post("/api/site/rerank", json={"weights": weights}, headers={"X-Session-Id": "site-none-x"})
        assert empty.status_code == 404
    for lang, words in (("ar", "أفضل الأماكن لفتح"), ("en", "Best places to open")):
        page = answer_report.render_html(user.answer_reports[-1], lang)
        assert words in page and ("الإرسال" in page or "Al-Irsal" in page)


def test_zoning_cut_short_is_dropped(session, monkeypatch):
    monkeypatch.setattr(association, "analyze", lambda *a, **k: analysis())
    monkeypatch.setattr("agent.tools.geomolg.features_in_box",
                        lambda key, bbox: {"status": "ok", "features": [], "truncated": True, "count": 20000})
    assert run(session)["dropped_criteria"]["zoning"] == "too_many_features"
