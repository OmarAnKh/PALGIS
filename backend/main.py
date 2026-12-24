"""PalGIS Assistant API (FastAPI). The React app in frontend/ calls these endpoints.

    uvicorn backend.main:app --port 8000          (Docker: started by scripts/start.py)
    API documentation: http://localhost:8000/docs

Each browser has its own conversation, found by the X-Session-Id header (backend/sessions.py).
The endpoints are normal (not async) functions on purpose: FastAPI runs them in a thread
pool, and the agent, the MCP calls and the database calls all wait (block) while they work.
If the React app has been built (frontend/dist), it is served at / as well.
"""
import asyncio
import copy
import csv
import os
import threading
from contextlib import asynccontextmanager
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from psycopg.errors import QueryCanceled

from agent.agent import PalGISAgent
from agent.mcp_hub import MCPHub, ServerUnavailable
from agent.osm_data import DEFAULT_GAP_M, FACILITY_TYPES
from agent.session import detect_language
from agent.tools import build_local_tools
from backend import ai_report, answer_report
from backend import report as report_page
from backend.sessions import SESSION_ID, UserState, area_json, get_user, state_json
from geo import association, db, helpers, routing, site_selection
from geo.business_categories import catalogue
from geo.db import DatabaseUnavailable

ROOT = Path(__file__).resolve().parent.parent
PCBS_DATA = ROOT / "pcbs_server" / "data"
INDEX_REPORT = ROOT / "docs_server" / "index_report.csv"
FRONTEND_DIST = Path(os.getenv("FRONTEND_DIST", ROOT / "frontend" / "dist"))
Language = Literal["ar", "en"]


# ------------------------------------------------------------------ start-up
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start the MCP servers once (they keep running) and stop them when the API stops."""
    hub = await asyncio.to_thread(MCPHub)
    app.state.hub, app.state.agent = hub, PalGISAgent(hub)
    if os.getenv("BUILD_NETWORKS_ON_START", "1") == "1":   # tests switch this off
        threading.Thread(target=build_road_networks, daemon=True, name="road-networks").start()
    yield
    await asyncio.to_thread(hub.close)


def build_road_networks() -> None:
    """Build missing routing networks (e.g. the national one after loading the seed) in the background,
    so no route question has to wait minutes for it. Uses its own database connection."""
    try:
        if db.has_pgrouting():
            for key in routing.build_missing_networks():
                print(f"Road network ready: {key}", flush=True)
    except Exception as error:   # no database / no pgRouting: routes say "not available" later
        print(f"Road networks not built: {error}", flush=True)


app = FastAPI(title="PalGIS Assistant API", lifespan=lifespan)


@app.middleware("http")
async def always_fresh_page(request: Request, call_next):
    """Tell the browser to check for a new version of the page every time, so a rebuilt app is
    loaded (an old open page kept running old code). Files in /assets have their version in
    their name, so they may be cached."""
    response = await call_next(request)
    if not request.url.path.startswith(("/api/", "/assets/")):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(DatabaseUnavailable)
def database_down(_request: Request, error: DatabaseUnavailable):
    return JSONResponse(status_code=503, content={"detail": str(error)})


@app.exception_handler(ServerUnavailable)
def server_down(_request: Request, error: ServerUnavailable):
    return JSONResponse(status_code=503, content={"detail": str(error)})


def current_user(x_session_id: str = Header(..., description="Random id the browser keeps")) -> UserState:
    if not SESSION_ID.match(x_session_id):
        raise HTTPException(400, "Bad X-Session-Id")
    return get_user(x_session_id)


# ------------------------------------------------------------------ request bodies
class AskBody(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    language: Language = "ar"
    refresh: bool = False      # True = «إعادة الحساب»: work the answer out again, don't use a saved one


class LocalityBody(BaseModel):
    pcbs_code: str


class PointBody(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    radius_m: int | None = Field(default=None, ge=50, le=5000)


class PolygonBody(BaseModel):
    geometry: dict


class RadiusBody(BaseModel):
    radius_m: int = Field(ge=50, le=5000)


class RoutePointsBody(BaseModel):
    """Start (A) and end (B) of a route, set on the map; null removes a point."""
    start: tuple[float, float] | None = None   # (lat, lon)
    end: tuple[float, float] | None = None


class ReportBody(BaseModel):
    language: Language = "ar"


class AssociationBody(BaseModel):
    categories: list[str] = Field(min_length=2, max_length=12)
    radius_m: Literal[250, 500, 1000] = 500
    min_support: float = Field(default=association.DEFAULT_SUPPORT, gt=0, le=1)
    min_confidence: float = Field(default=association.DEFAULT_CONFIDENCE, ge=0, le=1)
    min_lift: float = Field(default=association.DEFAULT_LIFT, ge=0, le=100)
    min_count: int = Field(default=association.DEFAULT_MIN_COUNT, ge=2, le=100_000)
    target: str | None = None


class SiteWeightsBody(BaseModel):
    """New weights for the site finder's criteria (any scale, e.g. 0-100); missing = 0."""
    weights: dict[Literal["rules", "competition", "roads", "zoning", "buildings"], float]
    preset: bool = False     # True = these are the business type's preset weights again


@app.post("/api/site/rerank")
def site_rerank(body: SiteWeightsBody, user: UserState = Depends(current_user)):
    """Rank the last site-finder result again with new weights (no database, no LLM: geo/site_selection.rank).
    The answer's report snapshot is updated too, so the printable report shows the final weights."""
    with user.lock:
        site = user.session.view.get("site")
        points = user.session.site_points.get(site["id"]) if site else None
        if not site or points is None:
            raise HTTPException(404, "No site-finder result to re-rank / لا توجد نتيجة لإعادة ترتيبها")
        site_selection.apply_weights(site, points, body.weights, "preset" if body.preset else "user")
        view = user.session.view
        view["table"] = site_selection.table_for(site)
        view["layers"] = [x for x in view.get("layers", []) if x["kind"] != "site"] + [site_selection.layer_for(site)]
        for snap in reversed(user.answer_reports):
            if snap and (snap["view"].get("site") or {}).get("id") == site["id"]:
                snap["view"].update(copy.deepcopy({k: view[k] for k in ("site", "table", "layers")}))
                snap.pop("ai_report", None)      # the AI text described the old ranking
                break
        return state_json(user)


@app.get("/api/associations/categories")
def association_categories():
    return {"categories": catalogue()}


@app.post("/api/associations/analyze")
def association_analysis(body: AssociationBody, user: UserState = Depends(current_user)):
    with user.lock:
        area = copy.deepcopy(user.session.study_area)
    if not area:
        raise HTTPException(400, "Select a study area first / اختر منطقة الدراسة أولاً")
    try:
        result = association.for_view(association.analyze(area["geometry"], **body.model_dump()))
    except QueryCanceled as error:
        raise HTTPException(400, "Analysis timed out; reduce the area or categories / "
                            "انتهت مهلة التحليل؛ قلّل المنطقة أو الفئات") from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    result["study_area"] = area_json(area)
    return result


# ------------------------------------------------------------------ data for the app
@lru_cache
def localities() -> list[dict]:
    with open(PCBS_DATA / "localities.csv", encoding="utf-8-sig") as f:
        return [{**row, "lat": float(row["lat"]), "lon": float(row["lon"])} for row in csv.DictReader(f)]


@lru_cache
def governorates() -> list[dict]:
    with open(PCBS_DATA / "governorates.csv", encoding="utf-8-sig") as f:
        return [{k: row[k] for k in ("name_ar", "name_en", "region")} for row in csv.DictReader(f)]


@lru_cache
def sample_data_loaded() -> bool:
    """True while any PCBS row is a SAMPLE row (the app then shows a warning banner)."""
    for name in ("population.csv", "census_2017.csv", "enrolment.csv"):
        with open(PCBS_DATA / name, encoding="utf-8-sig") as f:
            if any("SAMPLE" in row.get("source_title", "") for row in csv.DictReader(f)):
                return True
    return any(loc["pcbs_code"].startswith("SAMPLE") for loc in localities())


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/status")
def status(request: Request):
    """Live status for the app's status dot (checked every 30 s): each MCP server ("ok",
    "disabled" or an error), the PostGIS database, and the Groq models.
    /api/health stays a plain "ok" because the Docker healthcheck uses it."""
    try:
        db.one("SELECT 1 AS ok")
        database = "ok"
    except DatabaseUnavailable as error:
        database = f"error: {error}"
    agent = request.app.state.agent
    return {"servers": request.app.state.hub.status, "database": database,
            "model": agent.model, "fallback_model": agent.fallback_model}


@app.get("/api/meta")
def meta(request: Request):
    """Fixed information: localities, facility types, server status, models."""
    agent = request.app.state.agent
    return {"localities": [{k: loc[k] for k in ("pcbs_code", "name_ar", "name_en", "governorate", "lat", "lon")}
                           for loc in localities()],
            "governorates": governorates(),
            "facility_types": FACILITY_TYPES, "default_gap_m": DEFAULT_GAP_M,
            "sample_data": sample_data_loaded(), "servers": request.app.state.hub.status,
            "model": agent.model, "fallback_model": agent.fallback_model}


@app.get("/api/state")
def state(user: UserState = Depends(current_user)):
    """The current conversation: study area, map/table/chart data and messages."""
    return state_json(user)


# ------------------------------------------------------------------ asking
@app.post("/api/ask")
def ask(body: AskBody, request: Request, user: UserState = Depends(current_user)):
    """Ask the assistant one question. The answer is in the language the question is written in
    (the interface language is used only if the question has no letters)."""
    with user.lock:
        S = user.session
        S.language = detect_language(body.question, default=body.language)
        result = request.app.state.agent.ask(S, body.question, refresh=body.refresh)
        report_id = save_snapshot(user, body.question, result)
        user.messages.append({"role": "user", "content": body.question})
        user.messages.append({
            "role": "assistant", "content": result["answer"], "notice": result["notice"],
            "tool_log": result["tool_log"], "citations": result["view"].get("citations", []),
            "seconds": result["seconds"], "language": S.language, "cached": result.get("cached"),
            "has_report": any(e["tool"] == "get_population (all years)" for e in result["tool_log"]),
            "report_id": report_id})
        return state_json(user)


MAX_ANSWER_REPORTS = 30   # older snapshots are dropped (their map layers can be large)


def save_snapshot(user: UserState, question: str, result: dict) -> int:
    """Keep a copy of this answer's result so its report can be made later (even after more questions).
    Returns the snapshot's number, sent to the app with the message."""
    S = user.session
    built_report = any(e["tool"] == "get_population (all years)" for e in result["tool_log"])
    snap = {"question": question, "answer": result["answer"], "language": S.language,
            "created": datetime.now().isoformat(timespec="seconds"),
            "study_area": area_json(S.study_area), "view": copy.deepcopy(result["view"]),
            "new_map": result.get("new_map", True),
            "tool_log": list(result["tool_log"]),
            "locality_report": copy.deepcopy(S.report) if built_report else None}
    if not snap["new_map"]:
        # the map on screen still shows an EARLIER answer: don't put it in this answer's report
        snap["view"]["layers"] = []
    user.answer_reports.append(snap)
    if len(user.answer_reports) > MAX_ANSWER_REPORTS:
        user.answer_reports[-MAX_ANSWER_REPORTS - 1] = None   # keep numbering, free the memory
    return len(user.answer_reports) - 1


# ------------------------------------------------------------------ study area
@app.post("/api/area/locality")
def set_locality(body: LocalityBody, user: UserState = Depends(current_user)):
    row = next((loc for loc in localities() if loc["pcbs_code"] == body.pcbs_code), None)
    if row is None:
        raise HTTPException(404, "Unknown locality")
    with user.lock:
        user.session.set_locality(row, helpers.get_locality_boundary(row))
        user.session.view["layers"] = []
        return state_json(user)


@app.post("/api/area/point")
def set_point(body: PointBody, user: UserState = Depends(current_user)):
    with user.lock:
        user.session.set_point(body.lat, body.lon, body.radius_m)
        user.session.route_points = {}   # a normal click starts a new question: forget old route points A/B
        user.session.view["layers"] = []
        return state_json(user)


@app.post("/api/area/polygon")
def set_polygon(body: PolygonBody, user: UserState = Depends(current_user)):
    if body.geometry.get("type") not in ("Polygon", "MultiPolygon"):
        raise HTTPException(400, "The drawn shape must be a polygon")
    with user.lock:
        user.session.set_polygon(body.geometry)
        user.session.view["layers"] = []
        return state_json(user)


@app.post("/api/area/radius")
def set_radius(body: RadiusBody, user: UserState = Depends(current_user)):
    """Change the radius used around a clicked point (and redraw the current point's circle)."""
    with user.lock:
        S = user.session
        S.default_radius_m = body.radius_m
        if S.study_area and S.study_area["kind"] == "point":
            S.set_point(*S.study_area["point"], radius_m=body.radius_m)
        return state_json(user)


@app.post("/api/route/points")
def set_route_points(body: RoutePointsBody, user: UserState = Depends(current_user)):
    """Remember the route's start and end points (the study area does not change).
    The fastest_route tool uses them when the question names no place."""
    with user.lock:
        user.session.route_points = {k: tuple(v) for k, v in (("start", body.start), ("end", body.end)) if v}
        return state_json(user)


@app.post("/api/clear")
def clear(user: UserState = Depends(current_user)):
    with user.lock:
        user.session.clear()
        user.messages.clear()
        user.answer_reports.clear()
        return state_json(user)


# ------------------------------------------------------------------ report
@app.post("/api/report")
def build_report(body: ReportBody, request: Request, user: UserState = Depends(current_user)):
    """Build the one-page report for the current locality (same as asking for a report)."""
    with user.lock:
        S = user.session
        S.language = body.language
        if not S.study_area or S.study_area["kind"] != "locality":
            raise HTTPException(400, "Choose a locality first")
        hub = request.app.state.hub
        tool = {t.name: t for t in build_local_tools(hub, S)}["locality_report"]
        hub.run(tool.ainvoke({}), timeout=180)
        return state_json(user)


@app.get("/api/report/answer/{report_id}", response_class=HTMLResponse)
def get_answer_report(report_id: int, request: Request, lang: Language = "ar", ai: bool = True,
                      refresh: bool = False, user: UserState = Depends(current_user)):
    """The report of ONE answer (its question, answer, map, table, chart and sources), in Arabic or English.
    ai=true (default): Groq writes the title, summary, findings, map description and recommendations
    from the question, the answer, the map image and the data (backend/ai_report.py). The text is kept,
    so opening the report again is fast; refresh=true asks the model for a new text.
    If the model is not available, the report shows the data only (with a note saying why)."""
    snaps = user.answer_reports
    if not 0 <= report_id < len(snaps) or snaps[report_id] is None:
        raise HTTPException(404, "No report for this answer")
    snap = snaps[report_id]
    written = None
    if ai:
        saved = snap.setdefault("ai_report", {})          # language -> AI sections
        if refresh or lang not in saved:
            agent = request.app.state.agent
            written = ai_report.write_report(snap, lang, api_key=agent.api_key, text_model=agent.model)
            if written["status"] == "ok":
                saved[lang] = written                     # keep only good texts (a failure is retried)
        else:
            written = saved[lang]
    return answer_report.render_html(snap, lang, ai=written)


@app.get("/api/report", response_class=HTMLResponse)
def get_report(lang: Language = "ar", user: UserState = Depends(current_user)):
    """The report page (HTML) in Arabic or English."""
    if user.session.report is None:
        raise HTTPException(404, "No report yet")
    return report_page.render_html(user.session.report, lang)


# ------------------------------------------------------------------ documents
@app.get("/api/documents")
def documents(request: Request):
    """Indexed rules documents, and the indexing report (pages, passages, scanned pages)."""
    docs = request.app.state.hub.call("docs", "list_documents")
    index_report = []
    if INDEX_REPORT.exists():
        with open(INDEX_REPORT, encoding="utf-8") as f:
            index_report = list(csv.DictReader(f))
    return {"documents": docs.get("documents", []), "index_report": index_report}


@app.get("/api/passage")
def passage(doc_id: str, page: int, request: Request):
    """Full text of one page of a document (to show where a citation comes from)."""
    return request.app.state.hub.call("docs", "get_passage", {"doc_id": doc_id, "page": page})


# ------------------------------------------------------------------ the React app
# Registered last, so the /api routes above are matched first.
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
