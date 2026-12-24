"""The PalGIS agent: Groq LLM + tools from the MCP servers + our analysis tools.

    hub = MCPHub()                     # starts the 4 MCP servers once
    agent = PalGISAgent(hub)
    session = Session()
    result = agent.ask(session, "كم عدد الصيدليات في البيرة؟")
    print(result["answer"])

Flow of one question (ERD section 6.1): question + study area -> LLM -> tool calls -> tool
results -> short answer in the session's language (Arabic or English). Map/table/chart data
are left in session.view for the app.
"""
import copy
import json
import os
import time

import groq
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import ToolCallLimitMiddleware
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import BaseTool, StructuredTool
from langchain_groq import ChatGroq
from pydantic import Field, create_model

from agent import answer_cache, step_cache
from agent.mcp_hub import MCPHub, ServerUnavailable
from agent.prompts import SYSTEM_PROMPT
from agent.session import Session
from agent.tool_log import CURRENT_REASON
from agent.tools import build_local_tools, dumps

load_dotenv()

MAX_TOOL_CALLS = 6
HISTORY_TURNS = 4          # previous question/answer pairs sent to the model (tool results are dropped)
HISTORY_ANSWER_CHARS = 600 # each previous answer is cut to this (Groq free tier: ~8,000 tokens per request)
DESCRIPTION_CHARS = 400    # keep tool descriptions short (Groq token limits)
# MCP tools given to the model directly (None = all tools of that server). The ArcGIS (GeoMOLG) tools are
# used through our own geomolg_at_point / geomolg_in_area tools (agent/tools.py), which add the map and table.
MCP_TOOLS_FOR_LLM = {"pcbs": None}

# Fixed messages shown to the user, in both languages (S.language picks one)
MESSAGES = {
    "ar": {"rate_limit": "⏳ تم الوصول إلى حدّ الاستخدام لدى Groq؛ سنستخدم النموذج الاحتياطي وقد تستغرق الإجابة وقتاً أطول.",
           "rate_limit_final": "⚠️ تم تجاوز حدّ الاستخدام لدى Groq حالياً. يُرجى الانتظار دقيقة ثم إعادة المحاولة.",
           "no_key": "⚠️ لم يُضبط مفتاح GROQ_API_KEY في ملف ‎.env. أضف المفتاح ثم أعد تشغيل التطبيق.",
           "bad_key": "⚠️ مفتاح Groq غير صالح. تحقّق من GROQ_API_KEY في ملف ‎.env.",
           "error": "⚠️ حدث خطأ أثناء معالجة السؤال: {error}",
           "no_answer": "لم أتمكن من صياغة إجابة. حاول إعادة صياغة السؤال.",
           "too_large": "⚠️ السؤال يحتاج بيانات أكثر مما يسمح به حدّ Groq لكل طلب. جرّب منطقة أصغر أو سؤالاً أبسط، "
                        "أو اسأل عن شيء واحد في كل مرة."},
    "en": {"rate_limit": "⏳ The Groq usage limit was reached; switching to the fallback model, so the answer may "
                         "take longer.",
           "rate_limit_final": "⚠️ The Groq usage limit has been exceeded for now. Please wait a minute and try again.",
           "no_key": "⚠️ GROQ_API_KEY is not set in the .env file. Add the key and restart the app.",
           "bad_key": "⚠️ The Groq key is not valid. Check GROQ_API_KEY in the .env file.",
           "error": "⚠️ Something went wrong while answering the question: {error}",
           "no_answer": "I could not write an answer. Please rephrase the question.",
           "too_large": "⚠️ This question needs more data than Groq allows in one request. Try a smaller area or a "
                        "simpler question, or ask about one thing at a time."},
}
LANGUAGE_NAMES = {"ar": "Arabic", "en": "English"}
REASON_HELP = "One short sentence in the reply language: why this step is needed for the user's question."


def with_reason(t: BaseTool) -> StructuredTool:
    """The same tool with one more OPTIONAL argument, `reason`: the model says why it calls the tool, and
    the tool log shows it («لماذا؟»). Optional, so a missing reason never makes a tool call fail (the log
    then shows the fixed reason from agent/tool_reasons.py). `reason` is taken out before the tool runs."""
    schema = t.args_schema
    if isinstance(schema, dict):            # MCP tools describe their arguments as a JSON schema
        schema = copy.deepcopy(schema)
        schema.setdefault("properties", {})["reason"] = {"type": "string", "description": REASON_HELP}
    else:                                   # our own @tool functions: a pydantic model
        schema = create_model(f"{t.name}_with_reason", __base__=schema,
                              reason=(str, Field(default="", description=REASON_HELP)))

    async def run(reason: str = "", **kwargs):
        # this call's own copy (each parallel tool call is a separate asyncio task)
        token = CURRENT_REASON.set({"text": str(reason or "").strip()[:300], "used": False})
        try:
            return await t.ainvoke(kwargs)
        finally:
            CURRENT_REASON.reset(token)

    return StructuredTool(name=t.name, description=t.description, args_schema=schema, coroutine=run)


class PalGISAgent:
    def __init__(self, hub: MCPHub):
        self.hub = hub
        self.model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        self.fallback_model = os.getenv("GROQ_FALLBACK_MODEL", "openai/gpt-oss-20b")
        self.api_key = os.getenv("GROQ_API_KEY", "")

    # ------------------------------------------------------------ tools
    def _wrap_mcp_tool(self, server: str, t, S: Session) -> StructuredTool:
        """Wrap an MCP tool so every call is logged and PCBS figures reach the table."""
        hub = self.hub

        async def run(**kwargs):
            started = time.time()
            try:
                result = await hub.acall(server, t.name, kwargs)
            except ServerUnavailable as e:
                result = {"status": "source_unavailable", "source": server, "message": str(e)}
            S.log.add(started, server, t.name, kwargs, result)
            if server == "pcbs":
                record_pcbs(S, t.name, result)
            return dumps(result)

        return StructuredTool(name=t.name, description=(t.description or "")[:DESCRIPTION_CHARS],
                              args_schema=t.args_schema, coroutine=run)

    def tools_for(self, S: Session) -> list:
        tools = build_local_tools(self.hub, S)
        for server, wanted in MCP_TOOLS_FOR_LLM.items():
            for t in self.hub.tools.get(server, []):
                if wanted is None or t.name in wanted:
                    tools.append(self._wrap_mcp_tool(server, t, S))
        return [with_reason(t) for t in tools]

    # ------------------------------------------------------------ one question
    def _messages(self, S: Session, question: str, lean: bool = False) -> list:
        """History + the question. lean=True (after a 413 "request too large") sends no history."""
        msgs = []
        for q, a in ([] if lean else S.history[-HISTORY_TURNS:]):
            msgs += [HumanMessage(q), AIMessage(a[:HISTORY_ANSWER_CHARS])]
        msgs.append(HumanMessage(f"[{S.describe_area()} Reply language: {LANGUAGE_NAMES[S.language]}.]"
                                 f"\n\n{question}"))
        return msgs

    async def _run(self, model: str, S: Session, question: str, lean: bool = False) -> str:
        llm = ChatGroq(model=model, temperature=0, max_retries=3, api_key=self.api_key)
        graph = create_agent(llm, self.tools_for(S), system_prompt=SYSTEM_PROMPT,
                             middleware=[ToolCallLimitMiddleware(run_limit=MAX_TOOL_CALLS,
                                                                 exit_behavior="continue")])
        state = await graph.ainvoke({"messages": self._messages(S, question, lean)},
                                    config={"recursion_limit": 2 * MAX_TOOL_CALLS + 6})
        called = [c["name"] for m in state["messages"] if isinstance(m, AIMessage) for c in m.tool_calls]
        for msg in reversed(state["messages"]):
            if isinstance(msg, AIMessage) and msg.content and not msg.tool_calls:
                return (msg.content if isinstance(msg.content, str) else str(msg.content)), called
        return MESSAGES[S.language]["no_answer"], called

    async def _ask_with_retries(self, S: Session, question: str) -> tuple:
        """Returns ((answer, tools_called), model_used, notice). Handles rate limits, requests that are too
        large (413) and malformed tool calls."""
        model, notice, retried_tool_error, lean = self.model, "", False, False
        while True:
            try:
                return await self._run(model, S, question, lean), model, notice
            except groq.RateLimitError:
                if model == self.fallback_model:
                    return (MESSAGES[S.language]["rate_limit_final"], []), model, notice
                model, notice = self.fallback_model, MESSAGES[S.language]["rate_limit"]   # switch once
            except groq.APIStatusError as e:
                # 413 = one request is bigger than the per-minute token limit: try once more without the history
                if e.status_code != 413:
                    raise
                if lean:
                    return (MESSAGES[S.language]["too_large"], []), model, notice
                lean = True
            except groq.BadRequestError as e:
                # the model produced malformed tool arguments: retry once
                if "tool_use_failed" in str(e) and not retried_tool_error:
                    retried_tool_error = True
                    continue
                raise

    # ------------------------------------------------------------ saved answers
    def _cache_key(self, S: Session, question: str) -> tuple:
        """(key, data_version, meaning) of this question, or (None, None, None) = do not use saved answers."""
        if not (self.api_key and step_cache.enabled()):
            return None, None, None
        try:
            meaning = answer_cache.meaning_of(question, S.history, S.describe_area(), self.api_key)
            key = answer_cache.key_for(meaning, S, question) if meaning else None
            if not key:
                return None, None, None
            version = answer_cache.data_version(tuple(sorted(t.name for t in self.tools_for(S))))
            return key, version, meaning
        except Exception:   # noqa: BLE001 - saved answers are only an optimisation
            return None, None, None

    def _from_cache(self, S: Session, saved: dict, question: str, previous_layers, started: float) -> dict:
        """Give back a saved answer as if it had just been worked out (no tools, no big model)."""
        result = saved["result"]
        answer_cache.restore(S, saved)
        S.view = result.get("view") or {}
        if not result.get("new_map") and previous_layers:
            S.view["layers"] = previous_layers
        hit = answer_cache.hit_entry(saved, S.language)
        log = [hit] + list(result.get("tool_log") or [])
        S.log.entries.extend(log)
        S.history.append((question, result["answer"]))
        return {"answer": result["answer"], "notice": "", "new_map": result.get("new_map", False),
                "model": result.get("model", ""), "seconds": round(time.time() - started, 1), "tool_log": log,
                "llm_tools": [], "view": S.view, "cached": {"created": saved["created"], "hits": saved["hits"]}}

    def ask(self, S: Session, question: str, refresh: bool = False) -> dict:
        """Answer one question in S.language. Never raises: errors come back as a message.
        A question with the same meaning as one answered in the last 7 days gets the saved answer
        (agent/answer_cache.py), unless refresh=True («إعادة الحساب»), which works it out again."""
        msg = MESSAGES[S.language]
        previous_layers = S.view.get("layers")
        started = time.time()
        key, version, meaning = self._cache_key(S, question)
        before = answer_cache.session_state(S)
        saved = answer_cache.lookup(key, version) if key and not refresh else None
        if saved:
            return self._from_cache(S, saved, question, previous_layers, started)
        S.view, n_log = {}, len(S.log.entries)
        called = []
        if not self.api_key:
            answer, model, notice = msg["no_key"], "", ""
        else:
            try:
                (answer, called), model, notice = self.hub.run(self._ask_with_retries(S, question), timeout=180)
            except groq.AuthenticationError:
                answer, model, notice = msg["bad_key"], self.model, ""
            except groq.RateLimitError:
                answer, model, notice = msg["rate_limit_final"], self.model, ""
            except Exception as e:  # noqa: BLE001 - the app must not crash
                answer, model, notice = msg["error"].format(error=f"{type(e).__name__}: {str(e)[:200]}"), self.model, ""
        new_map = "layers" in S.view   # did THIS answer draw the map? (else the old map stays on screen)
        if not new_map and previous_layers:
            S.view["layers"] = previous_layers  # keep the last map for follow-up questions
        if S.view.get("citations"):
            S.view["citations"] = cited_passages(answer, S.view["citations"])
        S.history.append((question, answer))
        result = {"answer": answer, "notice": notice, "new_map": new_map, "model": model,
                  "seconds": round(time.time() - started, 1), "tool_log": S.log.entries[n_log:],
                  "llm_tools": called, "view": S.view}
        if key and answer_cache.worth_saving(result, [m for lang in MESSAGES.values() for m in lang.values()]):
            answer_cache.store(key, version, meaning, question, S.language, result,
                               answer_cache.state_to_save(before, S, meaning, result))
        return result


def record_pcbs(S: Session, tool: str, result) -> None:
    """Put PCBS figures in a table (and a chart and map layer for population change) for the app.
    Rows use fixed keys; the frontend shows the column names in Arabic or English."""
    if not isinstance(result, dict) or result.get("status") != "ok":
        return
    rows = S.view.setdefault("stats", [])
    src, url = result.get("source_title", ""), result.get("source_url", "")
    if tool == "population_change":
        ok = [r for r in result["value"] if r.get("status") == "ok"]
        for r in ok:
            rows.append({"indicator": "population_change", "pcbs_code": r["pcbs_code"], "locality": r["locality"],
                         "value": f"{r['start']} → {r['end']} ({r['percent_change']}%)", "unit": "persons",
                         "year": result["year"], "data_type": f"{r['start_type']} → {r['end_type']}",
                         "source": src, "url": url})
        S.view["chart"] = {"kind": "population_change", "year": result["year"],
                           "rows": [{"pcbs_code": r["pcbs_code"], "locality": r["locality"],
                                     "percent": r["percent_change"]} for r in ok]}
        # and on the map: one circle per locality centre, labelled with its change
        S.view.setdefault("layers", []).append({"kind": "population_change", "year": result["year"], "features": [
            {"pcbs_code": r["pcbs_code"], "name": r["locality"], "name_en": r.get("locality_en", ""),
             "lat": r["lat"], "lon": r["lon"], "percent": r["percent_change"], "change": r["absolute_change"]}
            for r in ok if "lat" in r]})
    elif "value" in result:
        rows.append({"indicator": tool, "pcbs_code": result.get("pcbs_code", ""),
                     "locality": result.get("locality") or result.get("governorate", ""),
                     "value": result["value"], "unit": result.get("unit", ""), "year": result.get("year", ""),
                     "data_type": result.get("data_type", ""), "source": src, "url": url})


def cited_passages(answer: str, passages: list) -> list:
    """Keep the passages the answer actually cites (title + page, in Arabic or English).
    If none match, keep them all."""
    lower = answer.lower()

    def is_cited(p: dict) -> bool:
        arabic = f"صفحة {p['page']}" in answer and p["title_ar"] in answer
        english = bool(p.get("title_en")) and f"page {p['page']}" in lower and p["title_en"].lower() in lower
        return arabic or english

    return [p for p in passages if is_cited(p)] or passages


if __name__ == "__main__":
    print(json.dumps(MCPHub().status, indent=1))
