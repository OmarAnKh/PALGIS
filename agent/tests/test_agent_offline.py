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
        AIMessage("", tool_calls=[{"name": "coverage_gap", "args": {"facility_type": "health"}, "id": "2"},
                                  {"name": "get_population", "args": {"pcbs_code": "SAMPLE-RAM", "year": 2026},
                                   "id": "3"}]),
        AIMessage("إجابة تجريبية"),
    ])
    monkeypatch.setattr(A, "ChatGroq", lambda **kw: FakeLLM(messages=script))
    S = Session()
    res = A.PalGISAgent(hub).ask(S, "حدد المناطق في رام الله التي تبعد أكثر من كيلومتر عن أقرب مركز صحي")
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

    async def fake_run(model, S, q):
        calls.append(model)
        if model == agent.model:
            raise groq.RateLimitError("429", body=None, response=httpx.Response(
                429, request=httpx.Request("POST", "https://api.groq.com")))
        return "ok", []

    agent._run = fake_run
    res = agent.ask(Session(), "سؤال")
    assert res["answer"] == "ok" and calls == [agent.model, agent.fallback_model] and res["notice"]


def test_osm_down_gives_clear_message(postgis, hub):
    S = Session()
    S.set_point(31.9038, 35.2034, 500)
    from agent.tools import build_local_tools
    tool = {t.name: t for t in build_local_tools(hub, S)}["nearest_facilities"]
    out = hub.run(tool.ainvoke({"facility_type": "pharmacies"}))
    assert "source_unavailable" in out and "OpenStreetMap" in out
