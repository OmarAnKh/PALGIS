"""Phase-1 check: are the database, all MCP servers and the Groq models ready?

    python -m scripts.check_servers            (Docker: docker compose run --rm app python -m scripts.check_servers)

0. Connects to PostGIS (DATABASE_URL) and measures one distance whose answer we know.
1. Starts every MCP server in mcp_servers.json and prints its tools and arguments.
2. Checks that the OSM tools we rely on (docs/osm_tools.md) really exist.
3. Checks the Groq key, that GROQ_MODEL and GROQ_FALLBACK_MODEL are active, and that each
   one can make a tool call. If the default model is not available it lists the active
   models so the team can choose (we never guess).
"""
import json
import os
import sys

from dotenv import load_dotenv

from agent.mcp_hub import MCPHub
from geo import db, helpers

load_dotenv()
OSM_TOOLS_WE_USE = {"search_category": "facilities by category in a bounding box (points)",
                    "geocode_address": "place name -> coordinates (not used by default; PCBS gives centres)"}


def check_db() -> bool:
    print("=" * 70, "\nPOSTGIS DATABASE\n" + "=" * 70)
    try:
        s = db.status()
        d = helpers.distance_m((31.90, 35.20), (31.91, 35.20))  # known answer: about 1,109 m
    except db.DatabaseUnavailable as e:
        print(e)
        return False
    print("PostgreSQL:", s["postgres"].split(",")[0])
    print("PostGIS:", s["postgis"][:60])
    print(f"Cached: {s['boundaries']} boundaries, {s['osm_requests']} OSM requests, {s['facilities']} facilities")
    ok = abs(d - 1109) < 5
    print(f"{'OK' if ok else 'WRONG'} test distance (31.90,35.20)->(31.91,35.20) = {d} m (expected ~1109 m)")
    return ok


def check_mcp() -> bool:
    print("=" * 70, "\nMCP SERVERS\n" + "=" * 70)
    hub = MCPHub()
    all_ok = True
    for name, info in hub.describe().items():
        print(f"\n[{name}] status: {info['status']}")
        if info["status"] not in ("ok", "disabled"):
            all_ok = False
        for t in info["tools"]:
            first_line = t["description"].splitlines()[0] if t["description"] else ""
            print(f"  - {t['name']}({', '.join(t['args'])}): {first_line[:90]}")
    osm = {t["name"] for t in hub.describe().get("osm", {}).get("tools", [])}
    print("\nOSM tools used by PalGIS:")
    for tool, why in OSM_TOOLS_WE_USE.items():
        print(f"  {'OK ' if tool in osm else 'MISSING'} {tool}: {why}")
        all_ok &= tool in osm
    print("  NOTE: search_category returns points only (OSM areas are dropped), and overpass-api.de refuses"
          " its requests (406, no User-Agent).
        geo/osm_fallback.py adds areas, and points when"
          " search_category fails (servers: OVERPASS_URLS).")
    try:
        print("\nTest call pcbs.find_locality('رام الله'):",
              json.dumps(hub.call("pcbs", "find_locality", {"name": "رام الله"}), ensure_ascii=False)[:150])
    except Exception as e:
        print("  PCBS test failed:", e)
        all_ok = False
    hub.close()
    return all_ok


def check_groq() -> bool:
    print("\n" + "=" * 70, "\nGROQ\n" + "=" * 70)
    key = os.getenv("GROQ_API_KEY", "")
    if not key:
        print("GROQ_API_KEY is empty. Copy .env.example to .env and add your key.")
        return False
    import groq
    client = groq.Groq(api_key=key)
    try:
        models = client.models.list().data
    except groq.AuthenticationError:
        print("The Groq key was rejected (401). Check GROQ_API_KEY in .env.")
        return False
    active = {m.id for m in models if getattr(m, "active", True)}
    ok = True
    for label, model in (("GROQ_MODEL", os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")),
                         ("GROQ_FALLBACK_MODEL", os.getenv("GROQ_FALLBACK_MODEL", "openai/gpt-oss-20b"))):
        if model not in active:
            print(f"✗ {label}={model} is NOT active on Groq.")
            ok = False
            continue
        try:  # does it really support tool calling?
            r = client.chat.completions.create(
                model=model, temperature=0, max_tokens=300,
                messages=[{"role": "user", "content": "What is the population of Ramallah in 2021? Use the tool."}],
                tools=[{"type": "function", "function": {
                    "name": "get_population", "description": "Population of a locality",
                    "parameters": {"type": "object", "properties": {"name": {"type": "string"},
                                                                    "year": {"type": "integer"}},
                                   "required": ["name", "year"]}}}])
            called = bool(r.choices[0].message.tool_calls)
            print(f"{'✓' if called else '?'} {label}={model} is active; tool call test: "
                  f"{'OK' if called else 'model answered without calling the tool'}")
        except Exception as e:
            print(f"✗ {label}={model} is active but the tool-call test failed: {str(e)[:150]}")
            ok = False
    if not ok:
        print("\nActive Groq chat models (check https://console.groq.com/docs/tool-use for tool support),"
              " then set GROQ_MODEL / GROQ_FALLBACK_MODEL in .env:")
        for m in sorted(active):
            if not any(x in m for x in ("whisper", "tts", "guard", "embed")):
                print("   ", m)
    return ok


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    db_ok = check_db()
    mcp_ok = check_mcp()
    groq_ok = check_groq()
    all_ok = db_ok and mcp_ok and groq_ok
    print("\nRESULT:", "all checks passed" if all_ok else "some checks failed (see above)")
    sys.exit(0 if all_ok else 1)
