"""Offline test of the whole agent loop: real MCP servers (PCBS, Docs, ArcGIS), a scripted fake LLM
instead of Groq, and fake OSM facilities (so no internet or API key is needed).
Geometry runs in PostGIS, so tests that touch a study area use the `postgis` fixture (conftest.py)."""
import random

import groq
import httpx
import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

import agent.agent as A
from agent import osm_data
from agent.mcp_hub import MCPHub
from agent.session import Session


class FakeLLM(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


async def fake_facilities(hub, facility_type, bbox):
    rnd = random.Random(facility_type)
    return [{"name": f"{facility_type}-{i}", "type": facility_type,
             "lat": rnd.uniform(bbox[0], bbox[2]), "lon": rnd.uniform(bbox[1], bbox[3])} for i in range(10)], "fake"


@pytest.fixture(scope="module")
def hub():
    return MCPHub(disabled={"osm"})


def test_agent_loop_logs_tools_and_fills_view(postgis, hub, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(osm_data, "get_facilities", fake_facilities)
    hub.status["osm"] = "ok"  # pretend OSM is up (facilities are faked above)
    script = iter([
        AIMessage("", tool_calls=[{"name": "set_study_area", "args": {"locality_name": "رام الله"}, "id": "1"}]),
        AIMessage("", tool_calls=[{"name": "coverage_gap", "args": {"facility_type": "health", "reason": "سبب الفجوة"},
                                   "id": "2"},
                                  {"name": "get_population", "args": {"pcbs_code": "301810", "year": 2021,
                                                                      "reason": "سبب السكان"}, "id": "3"}]),
        AIMessage("إجابة تجريبية"),
    ])
    monkeypatch.setattr(A, "ChatGroq", lambda **kw: FakeLLM(messages=script))
    S = Session()
    res = A.PalGISAgent(hub).ask(S, "حدد المناطق في رام الله التي تبعد أكثر من كيلومتر عن أقرب مركز صحي")
    # two tool calls in ONE model message (run at the same time): each step keeps its own reason
    by_tool = {e["tool"]: e for e in res["tool_log"]}
    assert by_tool["get_population"]["reason"] == "سبب السكان"
    gap_call = [e for e in res["tool_log"] if e["reason"] == "سبب الفجوة"]
    assert len(gap_call) == 1 and gap_call[0]["tool"] != "get_population"   # first step of coverage_gap only
    assert by_tool["find_locality"]["reason"] == ""                       # no reason given: fixed one shown
    assert all(e["why_ar"] and e["why_en"] and e["step_en"] for e in res["tool_log"])
    hub.status["osm"] = "disabled"
    assert res["answer"] == "إجابة تجريبية"
    assert res["llm_tools"] == ["set_study_area", "coverage_gap", "get_population"]
    tools = [e["tool"] for e in res["tool_log"]]
    assert "coverage_gap" in tools and "get_population" in tools
    assert any(l["kind"] == "gap" for l in res["view"]["layers"])
    assert S.study_area["name"] == "رام الله"


def test_rate_limit_switches_to_fallback_once(hub, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    agent, calls = A.PalGISAgent(hub), []

    async def fake_run(model, S, q, lean=False):
        calls.append(model)
        if model == agent.model:
            raise groq.RateLimitError("429", body=None, response=httpx.Response(
                429, request=httpx.Request("POST", "https://api.groq.com")))
        return "ok", []

    agent._run = fake_run
    res = agent.ask(Session(), "سؤال")
    assert res["answer"] == "ok" and calls == [agent.model, agent.fallback_model] and res["notice"]



def too_large():
    return groq.APIStatusError("413 Request too large", body=None, response=httpx.Response(
        413, request=httpx.Request("POST", "https://api.groq.com")))


def test_request_too_large_retries_without_history(hub, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    agent, calls = A.PalGISAgent(hub), []

    async def fake_run(model, S, q, lean=False):
        calls.append(lean)
        if not lean:
            raise too_large()
        return "ok", []

    agent._run = fake_run
    S = Session()
    S.history.append(("سؤال سابق", "جواب طويل " * 200))
    assert agent._messages(S, "سؤال", lean=True)[0].content.startswith("[")      # no history sent
    assert len(agent._messages(S, "سؤال")[1].content) == A.HISTORY_ANSWER_CHARS   # old answers are cut
    assert agent.ask(S, "سؤال")["answer"] == "ok" and calls == [False, True]


def test_request_still_too_large_gives_clear_message(hub, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    agent = A.PalGISAgent(hub)

    async def fake_run(model, S, q, lean=False):
        raise too_large()

    agent._run = fake_run
    S = Session()
    S.language = "en"
    assert agent.ask(S, "question")["answer"] == A.MESSAGES["en"]["too_large"]


def test_osm_down_gives_clear_message(postgis, hub):
    S = Session()
    S.set_point(31.9038, 35.2034, 500)
    from agent.tools import build_local_tools
    tool = {t.name: t for t in build_local_tools(hub, S)}["nearest_facilities"]
    out = hub.run(tool.ainvoke({"facility_type": "pharmacies"}))
    assert "source_unavailable" in out and "OpenStreetMap" in out


def test_built_up_tool_fills_table_and_layers(postgis, hub, monkeypatch):
    from agent import built_data
    from geo.tests.test_built_up import remove_fixture, save_fixture

    keys = dict(zip(("buildings", "roads"), save_fixture()))

    async def fake_features(kind, bbox):
        return keys[kind], "fake (downloaded 2026-12-04)"

    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(built_data, "get_features", fake_features)
    hub.status["osm"] = "ok"
    script = iter([
        AIMessage("", tool_calls=[{"name": "set_study_area", "args": {"locality_name": "رام الله"}, "id": "1"}]),
        AIMessage("", tool_calls=[{"name": "built_up", "args": {}, "id": "2"}]),
        AIMessage("إجابة"),
    ])
    monkeypatch.setattr(A, "ChatGroq", lambda **kw: FakeLLM(messages=script))
    try:
        res = A.PalGISAgent(hub).ask(Session(), "كم عدد المباني وطول الطرق في رام الله؟")
    finally:
        hub.status["osm"] = "disabled"
        remove_fixture()   # fake data must not stay in the cache
    assert res["llm_tools"] == ["set_study_area", "built_up"]
    kinds = {l["kind"] for l in res["view"]["layers"]}
    assert {"buildings", "roads"} <= kinds
    table = res["view"]["table"]
    assert table["kind"] == "built_up"
    assert {r["indicator"] for r in table["rows"]} >= {"building_count", "road_km", "coverage_percent"}


def test_fastest_route_tool_between_map_points(postgis, hub, monkeypatch):
    from agent import built_data
    from agent.tools import build_local_tools
    from geo import db
    from geo.tests import test_routing as T

    if not db.has_pgrouting():
        pytest.skip("pgRouting is not installed in this database")
    key = built_data.save("roads", T.BBOX, T.ROADS)

    async def fake_features(kind, bbox):
        return key, "fake (downloaded 2026-12-04)"

    monkeypatch.setattr(built_data, "get_features", fake_features)
    S = Session()
    tool = {t.name: t for t in build_local_tools(hub, S)}["fastest_route"]
    hub.status["osm"] = "ok"
    try:
        assert "need_start" in hub.run(tool.ainvoke({}))           # no place and no point A yet
        S.route_points = {"start": T.A, "end": T.C}
        out = hub.run(tool.ainvoke({}))
    finally:
        hub.status["osm"] = "disabled"
        db.query("DELETE FROM feature_fetch WHERE fetch_key = %(key)s", {"key": key})
    assert '"status": "ok"' in out and "estimated_minutes" in out and "one-way" in out
    route = next(l for l in S.view["layers"] if l["kind"] == "route")
    assert route["geojson"] and route["start"]["lat"] == T.A[0] and route["end"]["lon"] == T.C[1]
    assert S.view["table"]["kind"] == "route" and S.view["table"]["rows"][0]["name_en"] == "Main Street"
    assert any(e["tool"].startswith("pgr_dijkstra") for e in S.log.entries)
