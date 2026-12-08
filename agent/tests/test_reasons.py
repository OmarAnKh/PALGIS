"""Every step in the tool log has a plain name and a reason (agent/tool_reasons.py), and every tool given to
the model takes an optional `reason` that is removed before the tool runs (agent/agent.py with_reason)."""
import asyncio
import re
from pathlib import Path

import pytest
from langchain_core.tools import tool

from agent import agent as A
from agent.mcp_hub import MCPHub
from agent.session import Session
from agent.tool_log import CURRENT_REASON, ToolLog
from agent.tool_reasons import REASONS, reason_for

ROOT = Path(__file__).resolve().parent.parent.parent


@pytest.fixture(scope="module")
def hub():
    return MCPHub(disabled={"osm"})


def logged_step_names() -> set[str]:
    """The step names written in agent/tools.py: log("server", "name", ...) and logged_call(...)."""
    code = (ROOT / "agent" / "tools.py").read_text(encoding="utf-8")
    names = set(re.findall(r'(?:log|logged_call)\("\w+", "([^"]+)"', code))
    names |= {f"overpass {kind}" for kind in ("buildings", "roads")}          # log("osm", f"overpass {kind}")
    names |= set(re.findall(r'S\.log\.add\([^,]+, "\w+", "([^"]+)"', code))
    return names


def test_every_logged_step_has_a_reason(hub):
    mcp_tools = {t.name for tools in hub.tools.values() for t in tools}
    missing = sorted(n for n in logged_step_names() | mcp_tools if n not in REASONS)
    assert missing == []
    for r in REASONS.values():
        assert r["ar"] and r["en"] and r["step_ar"] and r["step_en"]
    assert reason_for("saved step: coverage_gap") == REASONS["saved step"]


def test_every_tool_takes_an_optional_reason(hub):
    for t in A.PalGISAgent(hub).tools_for(Session()):
        schema = t.args_schema if isinstance(t.args_schema, dict) else t.args_schema.model_json_schema()
        assert "reason" in schema["properties"], t.name
        assert "reason" not in schema.get("required", []), t.name


def test_reason_is_removed_before_the_tool_runs_and_logged_once():
    log, seen = ToolLog(), {}

    @tool
    async def demo(x: int) -> str:
        """A demo tool."""
        seen["x"] = x
        log.add(0, "test", "find_locality", {"x": x}, {"status": "ok"})
        log.add(0, "test", "get_population", {}, {"status": "ok"})
        return "done"

    wrapped = A.with_reason(demo)
    assert asyncio.run(wrapped.ainvoke({"x": 3, "reason": "لأن السؤال يحتاجه"})) == "done"
    assert seen == {"x": 3}
    assert [e["reason"] for e in log.entries] == ["لأن السؤال يحتاجه", ""]   # the model's reason: first step only
    assert log.entries[1]["why_en"] == REASONS["get_population"]["en"]
    assert asyncio.run(wrapped.ainvoke({"x": 4})) == "done"                  # no reason: still works
    assert CURRENT_REASON.get() is None
