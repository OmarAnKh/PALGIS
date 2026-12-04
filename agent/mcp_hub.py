"""MCPHub: starts the MCP servers from mcp_servers.json once and keeps them running.

Why: MCP servers are separate processes. Starting them for every question would be
slow (the docs server loads an embedding model), so we open one session per server
when the app starts and reuse it. The sessions live on a background asyncio event
loop; the Streamlit app and the CLI talk to it with hub.run(...).

If a server fails to start, it is marked unavailable and everything else still works.
"""
import asyncio
import atexit
import json
import os
import sys
import threading
from datetime import timedelta
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "mcp_servers.json"
START_TIMEOUT_S = 60
CALL_TIMEOUT_S = 20   # ERD: a server that does not answer within 20 s counts as failed


class ServerUnavailable(Exception):
    pass


def load_config(path: Path = CONFIG) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


class MCPHub:
    def __init__(self, config_path: Path = CONFIG, disabled: set[str] | None = None):
        self.config = load_config(config_path)
        self.disabled = disabled or set(filter(None, os.getenv("DISABLE_SERVERS", "").split(",")))
        self.sessions = {}      # server name -> ClientSession
        self.tools = {}         # server name -> list of LangChain tools
        self.status = {}        # server name -> "ok" or an error message
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.run(self._start_all(), timeout=START_TIMEOUT_S + 30)
        atexit.register(self.close)

    # -------------------------------------------------------------- start-up
    def _connection(self, cfg: dict) -> dict:
        command = sys.executable if cfg["command"] == "python" else cfg["command"]
        env = {**os.environ, "FASTMCP_LOG_LEVEL": "WARNING", **{k: str(v) for k, v in cfg.get("env", {}).items()}}
        return {"transport": "stdio", "command": command, "args": cfg.get("args", []),
                "env": env, "cwd": str(ROOT)}

    async def _keep_open(self, name: str, cfg: dict, ready: asyncio.Future):
        """Open one server session and keep it open until close() is called."""
        try:
            client = MultiServerMCPClient({name: self._connection(cfg)})
            async with client.session(name) as session:
                self.sessions[name] = session
                self.tools[name] = await load_mcp_tools(session, server_name=name)
                self.status[name] = "ok"
                ready.set_result(True)
                await self._stop.wait()
        except BaseException as e:  # noqa: BLE001 - any failure just disables this server
            if self.status.get(name) != "ok":
                self.status[name] = f"error: {type(e).__name__}: {str(e)[:150]}"
            self.sessions.pop(name, None)
            if not ready.done():
                ready.set_result(False)

    async def _start_all(self):
        self._stop = asyncio.Event()
        self._tasks, waits = [], []
        for name, cfg in self.config.items():
            if not cfg.get("enabled", True) or name in self.disabled:
                self.status[name] = "disabled"
                continue
            ready = self.loop.create_future()
            self._tasks.append(asyncio.create_task(self._keep_open(name, cfg, ready)))
            waits.append((name, ready))
        for name, ready in waits:
            try:
                await asyncio.wait_for(asyncio.shield(ready), START_TIMEOUT_S)
            except asyncio.TimeoutError:
                self.status[name] = "error: did not start within 60 s"

    def close(self) -> None:
        """Stop all servers cleanly (called automatically when Python exits)."""
        if self.loop.is_running() and not self._stop.is_set():
            async def _close():
                self._stop.set()
                await asyncio.wait(self._tasks, timeout=10)
            try:
                self.run(_close(), timeout=15)
            except Exception:
                pass
            self.loop.call_soon_threadsafe(self.loop.stop)

    # -------------------------------------------------------------- use
    def run(self, coro, timeout: float = 300):
        """Run a coroutine on the hub's event loop and wait for the result (from normal code)."""
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)

    def available(self, server: str) -> bool:
        return self.status.get(server) == "ok"

    async def acall(self, server: str, tool: str, args: dict | None = None):
        """Call one tool on one server and return its result as Python data (dict/list)."""
        if not self.available(server):
            raise ServerUnavailable(f"{server}: {self.status.get(server, 'not configured')}")
        try:
            result = await asyncio.wait_for(
                self.sessions[server].call_tool(tool, args or {},
                                                read_timeout_seconds=timedelta(seconds=CALL_TIMEOUT_S)),
                CALL_TIMEOUT_S + 5)
        except Exception as e:
            raise ServerUnavailable(f"{server}.{tool} failed: {type(e).__name__}: {e}") from e
        if result.isError:
            text = " ".join(getattr(c, "text", "") for c in result.content)
            raise ServerUnavailable(f"{server}.{tool} error: {text[:300]}")
        if result.structuredContent is not None:
            data = result.structuredContent
            # FastMCP wraps non-dict return values as {"result": ...}
            return data["result"] if set(data) == {"result"} else data
        texts = [c.text for c in result.content if hasattr(c, "text")]
        try:
            return json.loads(texts[0]) if len(texts) == 1 else [json.loads(t) for t in texts]
        except (json.JSONDecodeError, IndexError):
            return {"text": "\n".join(texts)}

    def call(self, server: str, tool: str, args: dict | None = None):
        """Same as acall, from normal (non-async) code such as the Streamlit app."""
        return self.run(self.acall(server, tool, args), timeout=CALL_TIMEOUT_S + 10)

    def describe(self) -> dict:
        """Every server's status and tool schemas (used by scripts/check_servers.py)."""
        return {name: {"status": self.status.get(name),
                       "tools": [{"name": t.name, "description": (t.description or "").strip(),
                                  "args": t.args} for t in self.tools.get(name, [])]}
                for name in self.config}
