"""Analysis tools the LLM can call (besides the PCBS and ArcGIS MCP tools).

Each tool gets data from the MCP servers (OSM, PCBS, Docs), does any maths with
geo/helpers.py, saves map/table/chart data in the session for the app, and returns a
SHORT JSON summary to the model. The model only writes the answer from these numbers.

The map/table/chart data in S.view are language-neutral: keys such as "kind", "indicator"
or "type" and names in both languages. The frontend shows them in Arabic or English.
"""
import asyncio
import json
import re
import time
from datetime import date
from typing import Literal

from langchain_core.tools import tool

from agent import osm_data
from agent.mcp_hub import MCPHub, ServerUnavailable
from agent.osm_data import DEFAULT_GAP_M
from agent.session import Session
from geo import helpers

FacilityType = Literal["schools", "health", "pharmacies", "parks"]
FETCH_MARGIN_M = 2000   # fetch facilities this far around the study area (edge effects, gaps)
LIST_LIMIT = 10         # facilities listed back to the model
def osm_note(source: str) -> str:
    """The note sent to the model with OSM results, with the day the data were downloaded
    (so it never has to guess a year). `source` comes from osm_data.get_facilities."""
    day = re.search(r"\d{4}-\d{2}-\d{2}", source or "")
    downloaded = day.group(0) if day else date.today().isoformat()   # no date = downloaded just now
    return (f"Mapped facilities from OpenStreetMap (may be incomplete), downloaded {downloaded}. "
            f"© OpenStreetMap contributors")
OSM_DOWN = {"status": "source_unavailable", "source": "OpenStreetMap (OSM MCP server)",
            "message": "مصدر OpenStreetMap غير متاح حالياً / The OSM source is unavailable right now"}


def dumps(data) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def facility_row(f: dict) -> dict:
    """One facility for the MODEL (short)."""
    row = {"name": f.get("name") or f.get("name_en") or "(no name)", "subtype": f.get("subtype", "")}
    if "distance_m" in f:
        row["distance_m"] = round(f["distance_m"])
    return row


def facility_view(f: dict, facility_type: str) -> dict:
    """One facility for the APP's table (names in both languages, type as a key)."""
    return {"name": f.get("name", ""), "name_en": f.get("name_en", ""), "type": facility_type,
            "subtype": f.get("subtype", ""),
            "distance_m": round(f["distance_m"]) if f.get("distance_m") is not None else None}


def area_names(area: dict) -> dict:
    """The study area's name in both languages (for table titles in the app)."""
    return {"name_ar": area.get("name", ""), "name_en": area.get("name_en", "")}


def build_local_tools(hub: MCPHub, S: Session) -> list:
    """Create the tools for one session (they read and write S)."""
    osm = {"source": ""}   # where the last OSM facilities came from (for the note to the model)

    # ------------------------------------------------------------ shared steps
    def log(server, name, inputs, result, started):
        S.log.add(started, server, name, inputs, result)

    async def logged_call(server, name, args):
        started = time.time()
        try:
            result = await hub.acall(server, name, args)
        except ServerUnavailable as e:
            result = {"status": "source_unavailable", "message": str(e)}
        log(server, name, args, result, started)
        return result

    async def resolve_locality(name: str):
        """-> (match, None) or (None, reply-for-the-model)."""
        res = await logged_call("pcbs", "find_locality", {"name": name})
        if res.get("status") != "ok":
            return None, res
        if res["count"] > 1:
            return None, {"status": "ambiguous", "matches": res["matches"],
                          "instruction": "Ask the user which locality they mean."}
        return res["matches"][0], None

    async def boundary_of(match: dict) -> dict:
        started = time.time()
        b = await asyncio.to_thread(helpers.get_locality_boundary, match)
        log("helpers", "get_locality_boundary", {"locality": match["name_ar"]},
            {"source": b["source"], "approximate": b["approximate"]}, started)
        return b

    async def facilities_around(geom, ftype: str, margin_m: float = FETCH_MARGIN_M):
        """All facilities of a type within margin_m of geom (deduplicated, cached)."""
        started = time.time()
        bbox = osm_data.bbox_of(geom, margin_m)
        try:
            facilities, source = await osm_data.get_facilities(hub, ftype, bbox)
        except ServerUnavailable as e:
            log("osm", "search_category", {"type": ftype}, {"status": "error", "message": str(e)}, started)
            raise
        log("osm", "search_category (+overpass)", {"type": ftype, "bbox": [round(v, 4) for v in bbox]},
            {"count": len(facilities), "source": source}, started)
        osm["source"] = source
        return facilities

    async def latest_population(code: str):
        for year in range(2026, 2016, -1):
            res = await logged_call("pcbs", "get_population", {"pcbs_code": code, "year": year})
            if res.get("status") == "ok":
                return res
            if res.get("status") == "source_unavailable":
                return res
        return {"status": "not_available"}

    def add_layer(kind: str, **data):
        S.view.setdefault("layers", []).append({"kind": kind, **data})

    def need_area():
        return {"status": "need_study_area",
                "instruction": "Ask the user to name a locality or click/draw on the map."}

    # ------------------------------------------------------------ tools
    @tool
    async def set_study_area(locality_name: str) -> str:
        """Set the study area to a locality by name (Arabic or English), e.g. «رام الله».
        Call it when the user names a place. If several localities match, ask the user."""
        match, problem = await resolve_locality(locality_name)
        if problem:
            return dumps(problem)
        b = await boundary_of(match)
        S.set_locality(match, b)
        add_layer("area")
        return dumps({"status": "ok", "locality": match["name_ar"], "locality_en": match.get("name_en", ""),
                      "pcbs_code": match["pcbs_code"],
                      "governorate": match["governorate"], "area_dunams": helpers.area_dunams(b["geometry"]),
                      "boundary_source": b["source"], "boundary_is_approximate": b["approximate"]})

    @tool
    async def find_facilities(facility_type: FacilityType, radius_m: int | None = None) -> str:
        """List and count mapped facilities of one type inside the current study area and show
        them on the map. facility_type: schools | health | pharmacies | parks.
        radius_m: only for a clicked point (e.g. «ضمن 500 متر»); otherwise leave empty."""
        if not S.study_area:
            return dumps(need_area())
        if radius_m and S.study_area["kind"] == "point":
            S.set_point(*S.study_area["point"], radius_m=radius_m)
        area = S.study_area
        try:
            facilities = await facilities_around(area["geometry"], facility_type)
        except ServerUnavailable:
            return dumps(OSM_DOWN)
        inside = helpers.add_distances(area["point"], helpers.facilities_within(area["geometry"], facilities))
        add_layer("area")
        add_layer("facilities", facility_type=facility_type, features=inside)
        S.view["table"] = {"kind": "facilities", "facility_type": facility_type, "area": area_names(area),
                           "rows": [facility_view(f, facility_type) for f in inside]}
        reply = {"status": "ok", "facility_type": facility_type, "study_area": S.area_name(),
                 "count": len(inside), "note": osm_note(osm["source"]),
                 "facilities": [facility_row(f) for f in inside[:LIST_LIMIT]]}
        if area["kind"] == "point":
            reply["radius_m"] = area["radius_m"]
            reply["distances_are_from"] = "the clicked point"
        else:
            reply["distances_are_from"] = "the study area centre"
        if not inside:
            reply["message"] = f"No mapped {facility_type} found in this area (this does not mean none exist)."
        return dumps(reply)

    @tool
    async def nearest_facilities(facility_type: FacilityType, n: int = 3) -> str:
        """The n nearest mapped facilities of one type to the clicked point (or the locality centre),
        with straight-line distances in metres. Example: «ما أقرب صيدلية إلى هذه النقطة؟»"""
        if not S.study_area:
            return dumps(need_area())
        point = S.study_area["point"]
        try:
            for search_m in (1000, 3000, 8000):  # widen the search until something is found
                facilities = await facilities_around(helpers.circle(*point, search_m), facility_type, margin_m=0)
                if facilities:
                    break
        except ServerUnavailable:
            return dumps(OSM_DOWN)
        near = helpers.nearest(point, facilities, max(1, min(n, 10)))
        add_layer("point", lat=point[0], lon=point[1])
        add_layer("facilities", facility_type=facility_type, features=near)
        S.view["table"] = {"kind": "nearest", "facility_type": facility_type, "area": area_names(S.study_area),
                           "rows": [facility_view(f, facility_type) for f in near]}
        return dumps({"status": "ok", "from": "clicked point" if S.study_area["kind"] == "point"
                      else f"centre of {S.area_name()}", "note": osm_note(osm["source"]),
                      "nearest": [facility_row(f) for f in near],
                      "message": "" if near else f"No mapped {facility_type} within 8 km."})

    @tool
    async def coverage_gap(facility_type: FacilityType | None = None, distance_m: int | None = None) -> str:
        """Parts of the study area farther than distance_m (straight line) from the nearest mapped
        facility: gap area in dunams and % of the area, drawn in red on the map.
        Defaults: health 1000 m, schools 500 m. For «غيّر المسافة إلى 800 متر» call it again with
        distance_m=800 (the facility type is remembered)."""
        if not S.study_area:
            return dumps(need_area())
        ftype = facility_type or S.last_gap_type or "health"
        dist = distance_m or S.last_distance.get(ftype) or DEFAULT_GAP_M[ftype]
        S.last_gap_type, S.last_distance[ftype] = ftype, dist
        area = S.study_area
        try:
            facilities = await facilities_around(area["geometry"], ftype, margin_m=max(FETCH_MARGIN_M, dist))
        except ServerUnavailable:
            return dumps(OSM_DOWN)
        near_area = helpers.facilities_near(area["geometry"], facilities, dist)
        started = time.time()
        gap = helpers.coverage_gap(area["geometry"], near_area, dist)
        log("helpers", "coverage_gap", {"type": ftype, "distance_m": dist},
            {"gap_dunams": gap["gap_dunams"], "gap_percent": gap["gap_percent"]}, started)
        inside = helpers.facilities_within(area["geometry"], near_area)
        add_layer("area")
        add_layer("served", geojson=gap["served"])
        add_layer("gap", geojson=gap["gap"])
        add_layer("facilities", facility_type=ftype, features=near_area)
        S.view["table"] = {"kind": "gap", "facility_type": ftype, "distance_m": dist, "area": area_names(area),
                           "rows": [{"indicator": "area_dunams", "value": gap["area_dunams"]},
                                    {"indicator": "gap_dunams", "value": gap["gap_dunams"]},
                                    {"indicator": "gap_percent", "value": gap["gap_percent"]},
                                    {"indicator": "facilities_inside", "value": len(inside)},
                                    {"indicator": "facilities_used", "value": len(near_area)}]}
        return dumps({"status": "ok", "study_area": S.area_name(), "facility_type": ftype, "distance_m": dist,
                      "area_dunams": gap["area_dunams"], "gap_dunams": gap["gap_dunams"],
                      "gap_percent": gap["gap_percent"], "facilities_inside_area": len(inside),
                      "facilities_used_including_nearby": len(near_area),
                      "boundary_is_approximate": area["approximate"], "note": osm_note(osm["source"])})

    @tool
    async def facility_rates(localities: list[str], facility_types: list[FacilityType] | None = None) -> str:
        """Mapped facility counts per locality and facilities per 1,000 residents (latest PCBS
        population). Use for per-capita questions and to COMPARE localities,
        e.g. localities=["رام الله","البيرة"], facility_types=["health"]. Shows a table and chart."""
        types = facility_types or osm_data.FACILITY_TYPES
        rows, out = [], []
        for name in localities[:3]:
            match, problem = await resolve_locality(name)
            if problem:
                out.append({"locality": name, **problem})
                continue
            b = await boundary_of(match)
            pop = await latest_population(match["pcbs_code"])
            item = {"locality": match["name_ar"], "locality_en": match.get("name_en", ""),
                    "boundary_is_approximate": b["approximate"],
                    "population": pop.get("value"), "population_year": pop.get("year"),
                    "population_type": pop.get("data_type"), "population_source": pop.get("source_title")}
            for ftype in types:
                try:
                    facilities = await facilities_around(b["geometry"], ftype)
                except ServerUnavailable:
                    return dumps(OSM_DOWN)
                count = len(helpers.facilities_within(b["geometry"], facilities))
                rate = helpers.per_1000(count, pop.get("value") or 0)
                item[f"{ftype}_count"], item[f"{ftype}_per_1000"] = count, rate
                rows.append({"pcbs_code": match["pcbs_code"], "locality_ar": match["name_ar"],
                             "locality_en": match.get("name_en", ""), "type": ftype, "count": count,
                             "population": pop.get("value"), "population_year": pop.get("year"),
                             "per_1000": rate})
            out.append(item)
        S.view["table"] = {"kind": "rates", "rows": rows}
        S.view["chart"] = {"kind": "rates", "rows": rows}   # bars: per 1,000 by locality and type
        return dumps({"status": "ok", "results": out, "note": osm_note(osm["source"])})

    @tool
    async def locality_report(locality_name: str | None = None) -> str:
        """Build the one-page locality report (population trend, facility counts and rates,
        health coverage gap, map, chart, up to 3 recommendations). The app shows it.
        Use for «أعطني تقريراً عن ...»."""
        if locality_name:
            match, problem = await resolve_locality(locality_name)
            if problem:
                return dumps(problem)
            S.set_locality(match, await boundary_of(match))
        if not S.study_area or S.study_area["kind"] != "locality":
            return dumps({"status": "need_locality", "instruction": "Ask which locality the report is for."})
        report = await build_report(S.study_area)
        if report.get("status") != "ok":
            return dumps(report)
        S.report = report
        return dumps({"status": "ok", "report_ready": True, "locality": S.area_name(),
                      "population": report["population_latest"], "population_change": report["population_change"],
                      "facilities": report["facility_summary"], "health_gap": report["gap_summary"],
                      "recommendations": [r[S.language] for r in report["recommendations"]],
                      "instruction": "Summarise in 3-6 sentences; the full report is shown by the app."})

    async def build_report(area: dict) -> dict:
        match = area["locality"]
        series = []
        for year in range(2017, 2027):
            res = await hub.acall("pcbs", "get_population", {"pcbs_code": match["pcbs_code"], "year": year}) \
                if hub.available("pcbs") else {}
            if res.get("status") == "ok":
                series.append({"year": year, "population": res["value"], "data_type": res["data_type"],
                               "source_title": res["source_title"], "source_url": res["source_url"]})
        S.log.add(time.time(), "pcbs", "get_population (2017-2026)", {"pcbs_code": match["pcbs_code"]},
                  {"count": len(series)})
        latest = series[-1] if series else None
        change = None
        if len(series) > 1:
            a, b = series[0], series[-1]
            change = {"from_year": a["year"], "to_year": b["year"], "start": a["population"],
                      "end": b["population"], "percent": round(100 * (b["population"] - a["population"])
                                                               / a["population"], 2)}
        facilities, summary = {}, []
        osm_ok = True
        for ftype in osm_data.FACILITY_TYPES:
            try:
                fac = await facilities_around(area["geometry"], ftype)
            except ServerUnavailable:
                osm_ok = False
                break
            inside = helpers.add_distances(area["point"], helpers.facilities_within(area["geometry"], fac))
            facilities[ftype] = {"inside": inside, "all": fac}
            summary.append({"type": ftype, "count": len(inside),
                            "per_1000": helpers.per_1000(len(inside), latest["population"] if latest else 0)})
        gap = None
        if osm_ok:
            dist = S.last_distance.get("health") or DEFAULT_GAP_M["health"]
            near = helpers.facilities_near(area["geometry"], facilities["health"]["all"], dist)
            gap = helpers.coverage_gap(area["geometry"], near, dist)
            S.view["layers"] = [{"kind": "area"}, {"kind": "served", "geojson": gap["served"]},
                                {"kind": "gap", "geojson": gap["gap"]}] + [
                {"kind": "facilities", "facility_type": t, "features": facilities[t]["inside"]}
                for t in facilities]
        gap_summary = None if gap is None else {k: gap[k] for k in
                                                ("distance_m", "gap_dunams", "gap_percent", "area_dunams")}
        S.view["table"] = {"kind": "facilities", "facility_type": None, "area": area_names(area),
                           "rows": [facility_view(f, t) for t in facilities for f in facilities[t]["inside"]]}
        S.view["chart"] = {"kind": "population", "area": area_names(area),
                           "rows": [{"year": s["year"], "population": s["population"]} for s in series]}
        return {"status": "ok", "name": area["name"], "name_en": area.get("name_en", ""),
                "locality": match, "boundary_source": area["source"],
                "boundary_approximate": area["approximate"], "population_series": series,
                "population_latest": latest, "population_change": change, "facility_summary": summary,
                "gap_summary": gap_summary, "gap_geojson": gap["gap"] if gap else None,
                "served_geojson": gap["served"] if gap else None,
                "area_geojson": area["geometry"],
                "facilities": {t: facilities[t]["inside"] for t in facilities}, "osm_available": osm_ok,
                "recommendations": recommendations(area_names(area), summary, change, gap_summary)}

    @tool
    async def search_documents(query: str, municipality: str | None = None,
                               doc_type: Literal["regulation", "instruction", "master_plan", "guideline"] | None = None
                               ) -> str:
        """Search the indexed Palestinian rules, regulations and instructions PDFs (Docs MCP server).
        ALWAYS use for questions about setbacks (ارتدادات), building ratios, floors, permitted uses,
        licensing (ترخيص) or instructions. Answer ONLY from the returned passages and cite title and page.
        query: ALWAYS in Arabic, in the words of the regulations (the documents are Arabic), even when the
        user writes in English, e.g. «الحد الأعلى لعدد الطوابق في المناطق السكنية»."""
        args = {"query": query, "top_k": 4}
        if municipality:
            args["municipality"] = municipality
        if doc_type:
            args["doc_type"] = doc_type
        res = await logged_call("docs", "search_documents", args)
        if res.get("status") != "ok":
            return dumps(res)
        S.view["citations"] = res["passages"]
        short = [{**{k: p.get(k, "") for k in ("title_ar", "title_en", "page", "article", "issuer", "year")},
                  "text": " ".join(p["text"].split()[:180])} for p in res["passages"]]
        return dumps({"status": "ok", "passages": short})

    return [set_study_area, find_facilities, nearest_facilities, coverage_gap, facility_rates,
            locality_report, search_documents]


TYPE_NAMES = {"ar": osm_data.NAMES_AR, "en": osm_data.NAMES_EN}


def recommendations(names: dict, summary: list, change: dict | None, gap: dict | None) -> list[dict]:
    """Up to 3 PRELIMINARY suggestions, each tied to a figure from the report (rule-based, no LLM).
    Each one in both languages: {"ar": "...", "en": "..."}. `names` = {"name_ar", "name_en"}."""
    recs = []
    name_ar, name_en = names["name_ar"], names["name_en"] or names["name_ar"]
    if gap and gap["gap_percent"] >= 10:
        recs.append({
            "ar": f"تبعد {gap['gap_percent']}% من مساحة {name_ar} ({gap['gap_dunams']} دونم) أكثر من "
                  f"{gap['distance_m']} م عن أقرب مرفق صحي مسجّل؛ يُقترح مراجعة التغطية الصحية في هذه المناطق "
                  f"والتحقق ميدانياً من اكتمال بيانات الخريطة.",
            "en": f"{gap['gap_percent']}% of {name_en} ({gap['gap_dunams']} dunams) is more than "
                  f"{gap['distance_m']} m from the nearest mapped health facility; review health coverage in "
                  f"these areas and check on the ground that the map data are complete."})
    if change and change["percent"] >= 10:
        recs.append({
            "ar": f"يُتوقع أن ينمو عدد السكان بنسبة {change['percent']}% بين {change['from_year']} و"
                  f"{change['to_year']}؛ يُقترح مراجعة كفاية الخدمات مقارنة بالنمو المتوقع.",
            "en": f"The population is projected to grow by {change['percent']}% between {change['from_year']} "
                  f"and {change['to_year']}; review whether services keep up with the expected growth."})
    rated = [s for s in summary if s["per_1000"] is not None]
    if rated:
        low = min(rated, key=lambda s: s["per_1000"])
        recs.append({
            "ar": f"أدنى معدل بين المرافق المسجّلة هو {TYPE_NAMES['ar'][low['type']]} ({low['per_1000']} لكل 1000 "
                  f"نسمة، {low['count']} مرفقاً)؛ يُقترح التحقق من اكتمال البيانات ودراسة الحاجة لهذا النوع من المرافق.",
            "en": f"The lowest rate among mapped facilities is {TYPE_NAMES['en'][low['type']].lower()} "
                  f"({low['per_1000']} per 1,000 residents, {low['count']} facilities); check that the data are "
                  f"complete and study the need for this type of facility."})
    return recs[:3]
