"""Tool log: one entry per tool call (time, server, tool, inputs, short result, duration, and WHY).
Shown under each answer in the panel «كيف حصلنا على هذه النتيجة؟».

Why a step was done:
- `reason`: the model's own sentence, given when it called the tool (agent/agent.py with_reason). One tool
  call can log several steps (e.g. set_study_area logs find_locality and get_locality_boundary); the model's
  reason goes on the FIRST step of the call, the others get only the fixed reason.
- `why_ar` / `why_en` and `step_ar` / `step_en`: a fixed reason and a plain step name for every step
  (agent/tool_reasons.py), shown when the model gave no reason. Both languages (the app picks one).

The model's reason travels in a ContextVar, not in a shared field: the model often calls several tools at
the same time, and each call (an asyncio task) has its own copy, so a reason never goes to the wrong step.
"""
import json
import time
from contextvars import ContextVar
from datetime import datetime

from agent.tool_reasons import reason_for

# {"text": the model's reason, "used": True once it is on a log entry} for the tool call running now
CURRENT_REASON: ContextVar[dict | None] = ContextVar("current_reason", default=None)


def summarize(result, limit: int = 220) -> str:
    """A short one-line summary of a tool result for the log."""
    if isinstance(result, dict):
        if result.get("status") not in (None, "ok"):
            return f"{result.get('status')}: {str(result.get('reason') or result.get('message', ''))[:limit]}"
        keys = [k for k in ("value", "count", "matches", "locality", "gap_percent", "source") if k in result]
        if keys:
            return json.dumps({k: result[k] for k in keys}, ensure_ascii=False, default=str)[:limit]
    return json.dumps(result, ensure_ascii=False, default=str)[:limit]


def model_reason() -> str:
    """The model's reason for the running tool call, the first time it is asked for ("" afterwards)."""
    current = CURRENT_REASON.get()
    if not current or current["used"]:
        return ""
    current["used"] = True
    return current["text"]


class ToolLog:
    def __init__(self):
        self.entries: list[dict] = []

    def start(self) -> float:
        return time.time()

    def add(self, started: float, server: str, tool: str, inputs: dict, result) -> None:
        why = reason_for(tool)
        self.entries.append({
            "time": datetime.now().strftime("%H:%M:%S"), "server": server, "tool": tool,
            "inputs": json.dumps(inputs, ensure_ascii=False, default=str)[:300],
            "result": summarize(result), "duration_s": round(time.time() - started, 2),
            "reason": model_reason(), "why_ar": why["ar"], "why_en": why["en"],
            "step_ar": why["step_ar"], "step_en": why["step_en"]})
