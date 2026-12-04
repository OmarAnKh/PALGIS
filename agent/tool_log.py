"""Tool log: one entry per tool call (time, server, tool, inputs, short result, duration).
Shown under each answer in the panel «كيف حصلنا على هذه النتيجة؟»."""
import json
import time
from datetime import datetime


def summarize(result, limit: int = 220) -> str:
    """A short one-line summary of a tool result for the log."""
    if isinstance(result, dict):
        if result.get("status") not in (None, "ok"):
            return f"{result.get('status')}: {str(result.get('reason') or result.get('message', ''))[:limit]}"
        keys = [k for k in ("value", "count", "matches", "locality", "gap_percent", "source") if k in result]
        if keys:
            return json.dumps({k: result[k] for k in keys}, ensure_ascii=False, default=str)[:limit]
    return json.dumps(result, ensure_ascii=False, default=str)[:limit]


class ToolLog:
    def __init__(self):
        self.entries: list[dict] = []

    def start(self) -> float:
        return time.time()

    def add(self, started: float, server: str, tool: str, inputs: dict, result) -> None:
        self.entries.append({
            "time": datetime.now().strftime("%H:%M:%S"), "server": server, "tool": tool,
            "inputs": json.dumps(inputs, ensure_ascii=False, default=str)[:300],
            "result": summarize(result), "duration_s": round(time.time() - started, 2)})
