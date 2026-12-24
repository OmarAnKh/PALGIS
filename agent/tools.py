"""Analysis tools the LLM can call (besides the PCBS MCP tools).

Each tool gets data from the MCP servers (OSM, PCBS, Docs, ArcGIS/GeoMOLG), does any maths with
geo/helpers.py, saves map/table/chart data in the session for the app, and returns a
SHORT JSON summary to the model. The model only writes the answer from these numbers.

Which source answers what (the system prompt says the same to the model):
  OpenStreetMap  mapped facilities, buildings, roads, routes (find_facilities ... fastest_route)
  GeoMOLG        official Ministry of Local Government layers OSM does not have: master-plan zones and their
                 building rules, Areas A/B/C, agricultural value, reserves, land cover, archaeological sites
                 (geomolg_at_point, geomolg_in_area). built_up switches to the GeoMOLG buildings by itself
                 when OSM has no mapped buildings in the area or is unavailable.

The map/table/chart data in S.view are language-neutral: keys such as "kind", "indicator"
or "type" and names in both languages. The frontend shows them in Arabic or English.
"""
import asyncio
import json
import math
import re
import time
from datetime import date
from typing import Literal

from langchain_core.tools import tool
from psycopg.errors import QueryCanceled

from agent import built_data, osm_data, step_cache
from agent.mcp_hub import MCPHub, ServerUnavailable
from agent.osm_data import DEFAULT_GAP_M
from agent.session import Session
from arcgis_server import geomolg
from common.text import normalize
from geo import association, db, helpers, palestine, routing, site_selection
from geo.business_categories import CATEGORIES

FacilityType = Literal["schools", "health", "pharmacies", "parks"]
# GeoMOLG layer keys (the rows of arcgis_server/layers.csv; a test checks they match)
GeomolgLayer = Literal["landuse", "abc_areas", "agri_value", "reserves", "land_cover", "archaeology", "buildings"]
GeomolgPointLayer = Literal["landuse", "abc_areas", "agri_value", "reserves", "land_cover"]
GEOMOLG_NOTE = ("Official data of the Palestinian Ministry of Local Government from GeoMOLG. Name the source as "
                "«بيانات وزارة الحكم المحلي (جيومولج)» / \"Ministry of Local Government data (GeoMOLG)\". "
                "Dunams, % and counts were measured by the system (PostGIS).")
GEOMOLG_GAZA_NOTE = (" The study area is in the Gaza Strip: these GeoMOLG layers cover the West Bank, so an empty "
                     "result here means 'no data', not 'none'. Say so.")
GEOMOLG_DOWN = {"status": "source_unavailable", "source": "GeoMOLG (arcgis MCP server)",
                "message": "مصدر جيومولج غير متاح حالياً / The GeoMOLG source is unavailable right now"}
CLASSES_FOR_MODEL = 12  # classes of an official layer listed back to the model
FETCH_MARGIN_M = 2000   # fetch facilities this far around the study area (edge effects, gaps)
LIST_LIMIT = 10         # facilities listed back to the model
def osm_note(source: str) -> str:
    """The note sent to the model with OSM results, with the day the data were downloaded
    (so it never has to guess a year). `source` comes from osm_data.get_facilities."""
    day = re.search(r"\d{4}-\d{2}-\d{2}", source or "")
    downloaded = day.group(0) if day else date.today().isoformat()   # no date = downloaded just now
    return (f"Mapped facilities from OpenStreetMap (may be incomplete), downloaded {downloaded}. "
            f"© OpenStreetMap contributors")
PUBLIC_FACILITIES = ("schools", "health", "parks")   # site_finder ranks places for BUSINESSES only
ROUTE_CANDIDATES = 15  # nearest facilities (straight line) compared by driving time
LANDMARK_KM = 25       # route ends farther apart than this: a landmark name may be in another town
LOCAL_SEARCH_DEG = 0.2  # ~20 km around the other end when a landmark is searched again


def _km(a: dict, b: dict) -> float:
    """Rough straight-line km between two {"lat", "lon"} (only to decide whether to search again;
    distances shown to the user come from PostGIS / pgRouting)."""
    dy = (a["lat"] - b["lat"]) * 111.0
    dx = (a["lon"] - b["lon"]) * 111.0 * math.cos(math.radians(a["lat"]))
    return math.hypot(dx, dy)
ROUTE_NOTE = ("Fastest DRIVING route on mapped OpenStreetMap roads (may be incomplete). The time is an ESTIMATE "
              "from typical speeds per road class: no traffic or traffic lights, and one-way streets are not "
              "considered. Checkpoints, closures and roads Palestinians may not use are NOT considered: say so.")
GAZA_OSM_NOTE = (" Gaza Strip: OpenStreetMap may not show the current situation (heavy destruction since October "
                 "2023); say so. / بيانات OpenStreetMap في غزة قد لا تعكس الوضع الحالي.")
NETWORK_PREPARING = {"status": "network_preparing",
                     "message": "جارٍ تجهيز شبكة الطرق لهذه المنطقة (بضع دقائق)، حاول مرة أخرى بعد قليل / "
                                "The road network for this area is being prepared (a few minutes); try again shortly."}
ROUTING_DOWN = {"status": "source_unavailable", "source": "pgRouting (PostGIS)",
                "message": "حساب المسارات غير متاح حالياً / Route finding is not available right now"}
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


MODEL_TOP_N = 5   # the model names the top 3-5; all 10 are in the panel (fewer tokens: Groq 413)


def site_row_for_model(row: dict, language: str) -> dict:
    """One ranked area, short for the model: street in the reply language, empty fields left out."""
    street = row["street"] if language == "ar" else (row["street_en"] or row["street"])
    out = {"rank": row["rank"], "score": row["score"], "label": row["label"],
           "street": street or f'{row["lat"]}, {row["lon"]}',
           "rule": " + ".join(row["antecedent"]),
           "weighted_confidence_percent": round(row["confidence"] * 100, 1),
           "times_chance": row["times_chance"], "rule_within_m": row["antecedent_m"],
           "competitor_m": row["competitor_m"], "road_m": row["road_m"],
           "zone": row["main_zone"], "zone_class": row["zone_class"]}
    if row["building_percent"] is not None:
        out["building_percent"] = row["building_percent"]
    if row["neutral"]:
        out["neutral"] = row["neutral"]
    return out


def rule_order(rule: dict) -> tuple:
    """Rules for the model: those found at the most businesses of THIS area first, then by times chance."""
    return -(rule.get("area_count") or 0), -(rule.get("times_chance") or 0)


def rule_for_model(rule: dict) -> dict:
    """A rule with ready-made percentages: the model must not turn fractions into % itself (golden rule 2)."""
    out = {"rule": " + ".join(rule["antecedent"]) + " => " + rule["consequent"],
           "weighted_support_percent": round(rule["support"] * 100, 1),
           "weighted_confidence_percent": round(rule["confidence"] * 100, 1),
           "lift": round(rule["lift"], 2), "city_businesses_with_rule": rule["count"]}
    if rule.get("times_chance"):
        out["times_chance"] = round(rule["times_chance"], 2)
    if "area_count" in rule:
        out["area_businesses_with_rule"] = rule["area_count"]
    return out


def short_source(source: dict | None) -> dict | None:
    """Where the association rules come from, short for the model (city names, no populations)."""
    if not source or source.get("kind") != "cities":
        return source
    return {"kind": "cities", "cities": [f'{c["name"]} / {c["name_en"]}' for c in source["cities"]],
            "city_businesses": source["basket_count"]}


def area_names(area: dict) -> dict:
    """The study area's name in both languages (for table titles in the app)."""
    return {"name_ar": area.get("name", ""), "name_en": area.get("name_en", "")}


def build_local_tools(hub: MCPHub, S: Session) -> list:
    """Create the tools for one session (they read and write S)."""
    osm = {"source": "", "gaza": False}   # where the last OSM data came from, and if it is in Gaza (for the note)

    # ------------------------------------------------------------ shared steps
    def remember_region(bbox: tuple) -> None:
        """Note whether the data just used are in the Gaza Strip (OSM there may be out of date)."""
        try:
            osm["gaza"] = palestine.region_of((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2) == "GZ"
        except db.DatabaseUnavailable:
            osm["gaza"] = False

    def note(source: str) -> str:
        """The OSM note for the model (+ the Gaza warning when the data are in Gaza)."""
        return osm_note(source) + (GAZA_OSM_NOTE if osm["gaza"] else "")

    async def features_in(kind: str, bbox: tuple) -> tuple[str, str]:
        """Buildings or roads covering bbox (agent/built_data.py), remembering the region."""
        remember_region(bbox)
        return await built_data.get_features(kind, bbox)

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
        remember_region(bbox)
        return facilities

    async def latest_population(code: str):
        for year in range(2026, 2016, -1):   # newest year that has data (2026)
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

    # ------------------------------------------------------------ GeoMOLG (official MoLG layers)
    def in_gaza(area: dict) -> bool:
        try:
            return palestine.region_of(*area["point"]) == "GZ"
        except db.DatabaseUnavailable:
            return False

    async def official_layer(key: str, area: dict) -> dict:
        """One GeoMOLG layer inside the study area, summarised by class in PostGIS (or the problem).
        The features are downloaded directly (arcgis_server/geomolg.py), not through the MCP server:
        a town can have thousands of them, like the Overpass downloads in agent/built_data.py."""
        if hub.status.get("arcgis") == "disabled":
            return GEOMOLG_DOWN
        bbox = osm_data.bbox_of(area["geometry"])
        started = time.time()
        res = await asyncio.to_thread(geomolg.features_in_box, key, bbox)
        log("arcgis", "query features (GeoMOLG)", {"layer": key, "bbox": [round(v, 4) for v in bbox]},
            {k: res[k] for k in ("status", "count", "truncated", "source", "reason", "error") if k in res}, started)
        if res["status"] != "ok":
            return res
        started = time.time()
        summary = await asyncio.to_thread(helpers.summarise_layer, area["geometry"], res["features"],
                                          res["layer"]["geometry"])
        log("helpers", "summarise_layer", {"layer": key},
            {"count": summary["count"], "classes": len(summary["classes"]),
             "covered_percent": summary["covered_percent"]}, started)
        return {"status": "ok", **res["layer"], **summary, "truncated": res["truncated"], "download": res["source"]}

    def show_official(summary: dict) -> None:
        """Draw an official layer (coloured by class) on the map."""
        add_layer("geomolg", layer=summary["layer"], name_ar=summary["name_ar"], name_en=summary["name_en"],
                  geometry=summary["geometry"], geojson=summary["map"],
                  classes=[{"category": c["category"], "category_en": c["category_en"]} for c in summary["classes"]])

    def official_buildings(summary: dict) -> dict:
        """The MoLG buildings layer in built_up's words."""
        return {"building_count": summary["count"], "footprint_dunams": summary["covered_dunams"],
                "coverage_percent": summary["covered_percent"], "building_types": summary["classes"][:5]}

    def official_building_rows(summary: dict) -> list:
        return [{"indicator": "geomolg_building_count", "value": summary["count"]},
                {"indicator": "geomolg_footprint_dunams", "value": summary["covered_dunams"]},
                {"indicator": "geomolg_coverage_percent", "value": summary["covered_percent"]}]

    async def buildings_from_geomolg(area: dict, include: str, why: str) -> str:
        """built_up when OpenStreetMap cannot answer at all: the buildings come from the official GeoMOLG layer
        (there is no official replacement for the roads here)."""
        if include == "roads":
            return dumps(OSM_DOWN)
        summary = await official_layer("buildings", area)
        if summary.get("status") != "ok":
            return dumps({**OSM_DOWN, "geomolg": summary.get("reason") or summary.get("message", "")})
        add_layer("area")
        show_official(summary)
        S.view["table"] = {"kind": "built_up", "area": area_names(area),
                           "rows": [{"indicator": "area_dunams", "value": summary["area_dunams"]}]
                           + official_building_rows(summary)}
        reply = {"status": "ok", "study_area": S.area_name(), "area_dunams": summary["area_dunams"],
                 "boundary_is_approximate": area["approximate"], **official_buildings(summary),
                 "building_source": f"GeoMOLG (Ministry of Local Government), because {why}",
                 "note": GEOMOLG_NOTE + (GEOMOLG_GAZA_NOTE if in_gaza(area) else "")}
        if include == "both":
            reply["roads"] = "not available: OpenStreetMap is unavailable and GeoMOLG roads are not used"
        return dumps(reply)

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
                 "count": len(inside), "note": note(osm["source"]),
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
                      else f"centre of {S.area_name()}", "note": note(osm["source"]),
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
        gap, saved = step_cache.run(helpers.coverage_gap, area["geometry"], near_area, dist)
        log("helpers", step_cache.step_name("coverage_gap", saved), {"type": ftype, "distance_m": dist},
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
                      "boundary_is_approximate": area["approximate"], "note": note(osm["source"])})

    @tool
    async def built_up(include: Literal["both", "buildings", "roads"] = "both") -> str:
        """Mapped buildings and roads in the current study area (OpenStreetMap): number of buildings,
        building footprint in dunams and as % of the area, road length in km (total and per road class).
        Draws them on the map. Use for «كم عدد المباني في هذه المنطقة؟», «ما طول الطرق؟», «نسبة البناء».
        include: both | buildings | roads. OpenStreetMap first; if it has no mapped buildings here (or is
        unavailable), the buildings come from the official GeoMOLG layer (building_source says which)."""
        if not S.study_area:
            return dumps(need_area())
        area = S.study_area
        if hub.status.get("osm") == "disabled":
            return await buildings_from_geomolg(area, include, "OpenStreetMap is switched off")
        bbox = osm_data.bbox_of(area["geometry"])
        keys, sources = {}, {}
        for kind in built_data.KINDS:
            if include != "both" and kind != include:
                continue
            started = time.time()
            try:
                keys[kind], sources[kind] = await features_in(kind, bbox)
            except ServerUnavailable as e:
                log("osm", f"overpass {kind}", {"bbox": [round(v, 4) for v in bbox]},
                    {"status": "error", "message": str(e)[:200]}, started)
                return await buildings_from_geomolg(area, include, "OpenStreetMap is unavailable right now")
            log("osm", f"overpass {kind}", {"bbox": [round(v, 4) for v in bbox]}, {"source": sources[kind]}, started)
        started = time.time()
        stats, saved = await asyncio.to_thread(step_cache.run, helpers.built_up, area["geometry"],
                                               keys.get("buildings"), keys.get("roads"),
                                               data_keys=[keys.get("buildings"), keys.get("roads")])
        log("helpers", step_cache.step_name("built_up", saved), {"include": include},
            {k: stats[k] for k in ("building_count", "footprint_dunams", "coverage_percent", "road_km")}, started)
        official = None
        if "buildings" in keys and stats["building_count"] == 0:
            # OpenStreetMap has no mapped buildings here: the official MoLG buildings layer may have them
            official = await official_layer("buildings", area)
        add_layer("area")
        if "buildings" in keys:
            add_layer("buildings", geojson=stats["buildings_map"])
        if "roads" in keys:
            add_layer("roads", geojson=stats["roads_map"])
        rows = [{"indicator": "area_dunams", "value": stats["area_dunams"]}]
        if "buildings" in keys:
            rows += [{"indicator": "building_count", "value": stats["building_count"]},
                     {"indicator": "footprint_dunams", "value": stats["footprint_dunams"]},
                     {"indicator": "coverage_percent", "value": stats["coverage_percent"]}]
        if "roads" in keys:
            rows += [{"indicator": "road_km", "value": stats["road_km"]}]
            rows += [{"indicator": "road_class", "road_class": c, "value": km}
                     for c, km in stats["road_km_by_class"].items()]
        reply = {"status": "ok", "study_area": S.area_name(), "area_dunams": stats["area_dunams"],
                 "boundary_is_approximate": area["approximate"],
                 "note": note(" ".join(sources.values())).replace("Mapped facilities", "Mapped buildings/roads")}
        if "buildings" in keys:
            reply.update({k: stats[k] for k in ("building_count", "footprint_dunams", "coverage_percent")})
            reply["building_source"] = "OpenStreetMap"
            if stats["buildings_on_map"] < stats["building_count"]:
                reply["map_note"] = f"Only {stats['buildings_on_map']} buildings are drawn on the map (all are counted)."
        if "roads" in keys:
            reply.update({"road_km": stats["road_km"], "road_km_by_class": stats["road_km_by_class"]})
        if official and official.get("status") == "ok" and official["count"]:
            show_official(official)
            rows += official_building_rows(official)
            reply.update(official_buildings(official))
            reply["building_source"] = ("GeoMOLG (Ministry of Local Government), because OpenStreetMap has no mapped "
                                        "buildings here")
            reply["note"] += " " + GEOMOLG_NOTE
        elif official:
            reply["geomolg_buildings"] = (official.get("reason") or official.get("message")
                                          or "the GeoMOLG buildings layer has none here either")
        S.view["table"] = {"kind": "built_up", "area": area_names(area), "rows": rows}
        return dumps(reply)

    @tool
    async def buildings_near_road(distance_m: int = 100, road_name: str | None = None) -> str:
        """Mapped buildings within distance_m metres of a road, shown on the map with the road and its buffer.
        The road: road_name (e.g. «شارع الإرسال» / "Al-Irsal Street") inside the study area, or, if no name
        is given, the mapped road nearest to the point the user clicked.
        Example: «اعرض المباني ضمن 100 متر من هذا الشارع»."""
        if not S.study_area:
            return dumps(need_area())
        if hub.status.get("osm") == "disabled":
            return dumps(OSM_DOWN)
        area = S.study_area
        if not road_name and area["kind"] != "point":
            return dumps({"status": "need_road", "instruction": "Ask the user to click on the road on the map "
                                                                 "or to give the road's name."})
        # where to look: around a clicked point (1 km), otherwise the study area
        clip = helpers.circle(*area["point"], 1000) if area["kind"] == "point" else area["geometry"]
        bbox = osm_data.bbox_of(clip, distance_m)
        keys = {}
        for kind in built_data.KINDS:
            started = time.time()
            try:
                keys[kind], source = await features_in(kind, bbox)
            except ServerUnavailable as e:
                log("osm", f"overpass {kind}", {"bbox": [round(v, 4) for v in bbox]},
                    {"status": "error", "message": str(e)[:200]}, started)
                return dumps(OSM_DOWN)
            log("osm", f"overpass {kind}", {"bbox": [round(v, 4) for v in bbox]}, {"source": source}, started)
        road = None
        if not road_name:
            road = await asyncio.to_thread(helpers.nearest_road, area["point"], keys["roads"])
            if not road:
                return dumps({"status": "no_road", "message": "No mapped road within 300 m of the clicked point.",
                              "note": note(source)})
        started = time.time()
        out, saved = await asyncio.to_thread(step_cache.run, helpers.buildings_near_road, clip, keys["roads"],
                                             keys["buildings"], distance_m, road_name,
                                             road["osm_id"] if road else None,
                                             data_keys=[keys["roads"], keys["buildings"]])
        log("helpers", step_cache.step_name("buildings_near_road", saved), {"road": road_name or road["osm_id"], "distance_m": distance_m},
            {k: out[k] for k in ("road_found", "road_km", "building_count", "footprint_dunams")}, started)
        if not out["road_found"]:
            return dumps({"status": "no_road", "message": f"No mapped road named '{road_name}' in the study area.",
                          "instruction": "Ask the user to check the name or click on the road.",
                          "note": note(source)})
        add_layer("area")
        add_layer("buffer", geojson=out["buffer_map"])
        add_layer("buildings", geojson=out["buildings_map"])
        add_layer("roads", geojson=out["road_map"])
        names = {"name_ar": (road or {}).get("name") or road_name or "", "name_en": (road or {}).get("name_en") or ""}
        S.view["table"] = {"kind": "built_up", "area": names, "rows": [
            {"indicator": "road_selected_km", "value": out["road_km"]},
            {"indicator": "buffer_m", "value": distance_m},
            {"indicator": "building_count", "value": out["building_count"]},
            {"indicator": "footprint_dunams", "value": out["footprint_dunams"]}]}
        reply = {"status": "ok", "road": road_name or (road["name"] or road["name_en"] or "(unnamed road)"),
                 "road_class": road["highway"] if road else None,
                 "road_distance_from_click_m": road["distance_m"] if road else None,
                 "road_length_used_km": out["road_km"], "distance_m": distance_m,
                 "building_count": out["building_count"], "footprint_dunams": out["footprint_dunams"],
                 "note": note(source).replace("Mapped facilities", "Mapped buildings/roads")}
        if area["kind"] == "point":
            reply["road_part_used"] = "within 1 km of the clicked point"
        return dumps(reply)

    async def place_point(place: str) -> dict | None:
        """A place name in Palestine -> {"lat", "lon", "name"}, or None if not found.
        The OSM MCP server's geocode_address first; Nominatim limited to Palestine if that finds nothing.
        If several places have the name, the one nearest the current study area is used."""
        started = time.time()
        try:
            hits = await hub.acall("osm", "geocode_address", {"address": place})
            hits = hits if isinstance(hits, list) else hits.get("results", []) if isinstance(hits, dict) else []
        except ServerUnavailable as e:
            hits = []
            log("osm", "geocode_address", {"address": place}, {"status": "error", "message": str(e)[:200]}, started)
        inside = []
        for hit in hits:
            lat, lon = float(hit.get("lat", 0)), float(hit.get("lon", 0))
            if palestine.in_palestine(lat, lon):
                inside.append({"lat": lat, "lon": lon, "name": hit.get("name") or place})
        if inside:
            if S.study_area:     # several places with this name: take the one nearest the study area
                c_lat, c_lon = helpers.centroid(S.study_area["geometry"])
                inside.sort(key=lambda h: (h["lat"] - c_lat) ** 2 + (h["lon"] - c_lon) ** 2)
            log("osm", "geocode_address", {"address": place}, inside[0], started)
            return inside[0]
        if hits:
            log("osm", "geocode_address", {"address": place}, {"status": "outside_palestine", "count": len(hits)},
                started)
        started = time.time()
        try:
            found = await asyncio.to_thread(helpers.geocode, place, palestine.PALESTINE_BOX)
            if found and not palestine.in_palestine(found["lat"], found["lon"]):
                found = None
        except Exception as e:   # no internet: just "not found"
            found = None
            log("helpers", "geocode (Nominatim)", {"place": place}, {"status": "error", "message": str(e)[:200]},
                started)
            return None
        log("helpers", "geocode (Nominatim)", {"place": place}, found or {"status": "not_found"}, started)
        return found

    def is_town_name(place: str) -> bool:
        """True if the name is a PCBS locality («نابلس»), not a landmark («دوار المنارة»)."""
        from pcbs_server.server import find_locality      # plain Python: reads the PCBS CSV files
        found = find_locality(place)
        return found.get("status") == "ok" and any(
            normalize(place) in (normalize(m["name_ar"]), normalize(m["name_en"])) for m in found["matches"])

    async def place_near(place: str, other: dict) -> dict | None:
        """The place searched again, only within ~20 km of the route's other end (Nominatim)."""
        box = (other["lat"] - LOCAL_SEARCH_DEG, other["lon"] - LOCAL_SEARCH_DEG,
               other["lat"] + LOCAL_SEARCH_DEG, other["lon"] + LOCAL_SEARCH_DEG)
        started = time.time()
        try:
            found = await asyncio.to_thread(helpers.geocode, place, box)
        except Exception:   # noqa: BLE001 - no internet: keep the first result
            return None
        log("helpers", "geocode (Nominatim)", {"place": place, "near": [round(other["lat"], 4),
                                                                         round(other["lon"], 4)]},
            found or {"status": "not_found"}, started)
        return found

    @tool
    async def fastest_route(to_place: str | None = None, from_place: str | None = None,
                            to_facility_type: FacilityType | None = None) -> str:
        """Fastest DRIVING route on the mapped roads, drawn on the map: distance (km), ESTIMATED time
        (minutes) and the streets in order. Start: from_place (a place name, e.g. «دوار المنارة»), else the
        start point A the user set on the map, else the clicked point. End: to_place (a place name), else the
        end point B set on the map; OR to_facility_type = the nearest facility of that type BY DRIVING TIME.
        Place names: write them IN ARABIC (OpenStreetMap names here are Arabic), e.g. "Ramallah Governmental
        Hospital" -> «مستشفى رام الله الحكومي».
        Examples: «ما أسرع طريق من دوار المنارة إلى بلدية البيرة؟» (from_place, to_place);
        «أقرب مركز صحي بالسيارة من هذه النقطة» (to_facility_type="health")."""
        try:
            ok = await asyncio.to_thread(db.has_pgrouting)
        except db.DatabaseUnavailable:
            ok = False
        if not ok:
            return dumps(ROUTING_DOWN)
        if hub.status.get("osm") == "disabled":
            return dumps(OSM_DOWN)
        # ---- start point
        if from_place:
            start = await place_point(from_place)
            if not start:
                return dumps({"status": "place_not_found", "place": from_place,
                              "instruction": "If the name was not in Arabic, call fastest_route once more with its "
                                             "Arabic name. Otherwise say the place was not found and ask "
                                             "the user to set "
                                             "the start point A on the map with the route button."})
        elif S.route_points.get("start"):
            lat, lon = S.route_points["start"]
            start = {"lat": lat, "lon": lon, "name": ""}
        elif S.study_area and S.study_area["kind"] == "point":
            lat, lon = S.study_area["point"]
            start = {"lat": lat, "lon": lon, "name": ""}
        else:
            return dumps({"status": "need_start", "instruction": "Ask where the route starts: a place name, or set "
                                                                 "point A on the map with the route button."})
        # ---- end point(s)
        candidates = []
        if to_facility_type:
            try:
                near = await facilities_around(helpers.circle(start["lat"], start["lon"], 5000), to_facility_type,
                                               margin_m=0)
            except ServerUnavailable:
                return dumps(OSM_DOWN)
            candidates = helpers.nearest((start["lat"], start["lon"]), near, ROUTE_CANDIDATES)
            if not candidates:
                return dumps({"status": "ok", "message": f"No mapped {to_facility_type} within 5 km of the start.",
                              "note": note(osm["source"])})
            ends = [{"lat": f["lat"], "lon": f["lon"], "name": f.get("name") or f.get("name_en") or "",
                     "name_en": f.get("name_en", "")} for f in candidates]
        elif to_place:
            end = await place_point(to_place)
            if not end:
                return dumps({"status": "place_not_found", "place": to_place,
                              "instruction": "If the name was not in Arabic, call fastest_route once more with its "
                                             "Arabic name. Otherwise say the place was not found and ask "
                                             "the user to set "
                                             "the end point B on the map with the route button."})
            if from_place and _km(start, end) > LANDMARK_KM:
                # A landmark name can exist in several towns (there is a «دوار المنارة» in Ramallah AND in
                # Hebron). Ends this far apart: look for the landmark again near the other end. Town names
                # are not searched again («نابلس» would find "Nablus Street" in Al-Bireh).
                if not is_town_name(from_place):
                    start = await place_near(from_place, end) or start
                elif not is_town_name(to_place):
                    end = await place_near(to_place, start) or end
            ends = [end]
        elif S.route_points.get("end"):
            lat, lon = S.route_points["end"]
            ends = [{"lat": lat, "lon": lon, "name": ""}]
        else:
            return dumps({"status": "need_end", "instruction": "Ask where the route ends: a place name, a facility "
                                                               "type, or set point B on the map with the route button."})
        # ---- the West Bank and Gaza road networks are not connected
        start_region = palestine.region_of(start["lat"], start["lon"])
        end_regions = [palestine.region_of(p["lat"], p["lon"]) for p in ends]
        if start_region and all(r and r != start_region for r in end_regions):
            names = {"WB": "West Bank", "GZ": "Gaza Strip"}
            return dumps({"status": "no_route", "reason": "different_regions",
                          "message": f"The start is in the {names[start_region]} and the destination in the "
                                     f"{names[end_regions[0]]}: there is no road connection between them that "
                                     "Palestinians can drive (the two road networks are separate).",
                          "note": ROUTE_NOTE})
        # ---- roads around start and end, then the route (pgRouting)
        everything = {"type": "MultiPoint", "coordinates": [[p["lon"], p["lat"]] for p in [start, *ends]]}
        bbox = osm_data.bbox_of(everything, 2000)
        started = time.time()
        try:
            roads_key, source = await features_in("roads", bbox)
        except ServerUnavailable as e:
            log("osm", "overpass roads", {"bbox": [round(v, 4) for v in bbox]},
                {"status": "error", "message": str(e)[:200]}, started)
            return dumps(OSM_DOWN)
        log("osm", "overpass roads", {"bbox": [round(v, 4) for v in bbox]}, {"source": source}, started)
        # the national network is built at app start / by scripts.load_osm, never inside a question
        if not routing.network_ready(roads_key) and (
                routing.is_building(roads_key) or routing.road_count(roads_key) > routing.INLINE_MAX_ROADS):
            routing.build_in_background(roads_key)
            log("pgrouting", "build_network (background)", {"roads": roads_key}, NETWORK_PREPARING, time.time())
            return dumps(NETWORK_PREPARING)
        started = time.time()
        route, saved = await asyncio.to_thread(step_cache.run, routing.fastest_route, roads_key,
                                               (start["lat"], start["lon"]), [(p["lat"], p["lon"]) for p in ends],
                                               data_keys=[roads_key], keep=lambda r: r.get("found"))
        log("pgrouting", step_cache.step_name("pgr_dijkstra (fastest_route)", saved),
            {"from": from_place or "map point", "to": to_place or to_facility_type or "map point B",
             "destinations": len(ends)},
            {k: route.get(k) for k in ("found", "reason", "distance_km", "minutes")}, started)
        route_note = note(source).replace("Mapped facilities", "Mapped roads") + " " + ROUTE_NOTE
        if not route["found"]:
            messages = {"start_far_from_road": f"The start is more than {routing.SNAP_MAX_M} m from a mapped road.",
                        "end_far_from_road": f"The destination is more than {routing.SNAP_MAX_M} m from a mapped road.",
                        "no_path": "No connected route was found on the mapped roads."}
            return dumps({"status": "no_route", "message": messages[route["reason"]], "note": route_note})
        end = ends[route["end_index"]]
        straight = helpers.distance_m((start["lat"], start["lon"]), (end["lat"], end["lon"]))
        add_layer("route", geojson=route["line"],
                  start={"lat": start["lat"], "lon": start["lon"], "name": start["name"]},
                  end={"lat": end["lat"], "lon": end["lon"], "name": end["name"]})
        if to_facility_type:
            add_layer("facilities", facility_type=to_facility_type, features=[candidates[route["end_index"]]])
        S.view["table"] = {"kind": "route", "distance_km": route["distance_km"], "minutes": route["minutes"],
                           "from": {"name_ar": start["name"], "name_en": start["name"]},
                           "to": {"name_ar": end["name"], "name_en": end.get("name_en") or end["name"]},
                           "rows": route["streets"]}
        named = [st for st in route["streets"] if st["name"] or st["name_en"]]
        return dumps({"status": "ok", "from": from_place or start["name"] or "point A / clicked point",
                      "to": end["name"] or to_place or "point B",
                      "to_facility_type": to_facility_type,
                      "distance_km": route["distance_km"], "estimated_minutes": route["minutes"],
                      "straight_line_km": round(straight / 1000, 2),
                      "start_to_road_m": route["start_snap_m"], "end_to_road_m": route["end_snap_m"],
                      "main_streets": [st["name"] or st["name_en"] for st in named if st["km"] >= 0.1][:8],
                      "destinations_compared": len(ends) if to_facility_type else None,
                      "note": route_note})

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
        return dumps({"status": "ok", "results": out, "note": note(osm["source"])})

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
        S.log.add(time.time(), "pcbs", "get_population (all years)", {"pcbs_code": match["pcbs_code"]},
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
            gap, saved = step_cache.run(helpers.coverage_gap, area["geometry"], near, dist)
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

    @tool
    async def geomolg_at_point(layers: list[GeomolgPointLayer] | None = None) -> str:
        """OFFICIAL data of the Ministry of Local Government (GeoMOLG) at the clicked point; OpenStreetMap has
        none of it: master-plan zone (landuse) WITH that zone's building rules (floors, height, building ratios,
        setbacks, minimum plot), Area A/B/C (abc_areas), agricultural land value (agri_value), nature reserve
        (reserves), land cover (land_cover). layers: some of these keys (empty = all).
        Example: «ما تصنيف الأرض في هذه النقطة وكم طابقاً يُسمح بالبناء؟»"""
        if not S.study_area:
            return dumps({"status": "need_point", "instruction": "Ask the user to click the place on the map."})
        lat, lon = S.study_area["point"]
        args = {"lat": lat, "lon": lon}
        if layers:
            args["layers"] = list(layers)
        res = await logged_call("arcgis", "geomolg_at_point", args)
        if res.get("status") != "ok":
            return dumps(res)
        add_layer("point", lat=lat, lon=lon)
        S.view["table"] = {"kind": "geomolg_point", "lat": lat, "lon": lon, "rows": [
            {"layer": item["layer"], "name_ar": item["name_ar"], "name_en": item["name_en"], "field": field,
             "value": value}
            for item in res["layers"] for feature in item.get("features", [])[:1] for field, value in feature.items()]}
        where = "the clicked point" if S.study_area["kind"] == "point" else \
            f"the centre point of {S.area_name()} (no point was clicked: say so)"
        return dumps({"status": "ok", "point": where, "layers": res["layers"],
                      "instruction": "A layer with found=false has nothing at this point (e.g. no APPROVED master "
                                     "plan in GeoMOLG covers it): say that, do not guess a zone or rule.",
                      "note": GEOMOLG_NOTE + (GEOMOLG_GAZA_NOTE if in_gaza(S.study_area) else "")})

    @tool
    async def geomolg_in_area(layer: GeomolgLayer) -> str:
        """Break the study area down by an OFFICIAL GeoMOLG layer of the Ministry of Local Government (OpenStreetMap
        does not have these): landuse = master-plan zones, abc_areas = Areas A/B/C, agri_value = agricultural land
        value, reserves = nature reserves, land_cover, archaeology = archaeological sites (count and names),
        buildings = MoLG buildings. Gives dunams and % of the area per class (counts for sites) and draws them.
        Example: «ما نسبة المناطق المصنفة ج في بيت ساحور؟» -> layer="abc_areas"."""
        if not S.study_area:
            return dumps(need_area())
        area = S.study_area
        summary = await official_layer(layer, area)
        if summary.get("status") != "ok":
            return dumps(summary)
        add_layer("area")
        show_official(summary)
        S.view["table"] = {"kind": "geomolg", "layer": layer, "geometry": summary["geometry"],
                           "layer_name": {"name_ar": summary["name_ar"], "name_en": summary["name_en"]},
                           "area": area_names(area), "rows": summary["classes"]}
        reply = {"status": "ok", "study_area": S.area_name(), "layer": summary["name_en"],
                 "layer_ar": summary["name_ar"], "area_dunams": summary["area_dunams"],
                 "boundary_is_approximate": area["approximate"], "features_inside": summary["count"],
                 "classes": summary["classes"][:CLASSES_FOR_MODEL],
                 "note": GEOMOLG_NOTE + (GEOMOLG_GAZA_NOTE if in_gaza(area) else "")}
        if summary["geometry"] == "polygon":
            reply["layer_covers_percent_of_area"] = summary["covered_percent"]
        if summary["truncated"]:
            reply["warning"] = (f"Only the first {summary['count']} features were downloaded: say the figures "
                                "may be incomplete.")
        if not summary["classes"]:
            reply["message"] = (f"The GeoMOLG layer has nothing in this area (it covers: {summary['coverage']}). "
                                "Say that no data were found, not that there is nothing.")
        return dumps(reply)

    @tool
    async def spatial_associations(categories: list[str] | None = None, target: str | None = None,
                                   radius_m: Literal[250, 500, 1000] = 500) -> str:
        """Discover spatial association rules or explore locations for a target business.
        Categories: schools, health, pharmacies, parks, hairdressers (includes salons), cafes,
        restaurants, supermarkets, convenience, bakeries, banks, clothes. target must be one
        of the selected categories; omit for discovery. radius_m: neighbours counted within 250, 500 or
        1000 m of each business, nearer ones weigh more (IDW).
        Example: «اكتشف الارتباطات بين الأنشطة واقترح مناطق لصالون حلاقة».
        Uses an imported OSM snapshot, not live business success or demand data.
        """
        if not S.study_area:
            return dumps(need_area())
        selected = categories if categories is not None else list(CATEGORIES)
        started = time.time()
        try:
            result = await asyncio.to_thread(association.analyze, S.study_area["geometry"],
                                             selected, radius_m, target=target)
        except QueryCanceled:
            return dumps({"status": "not_available", "message":
                          "Analysis timed out; reduce the area or categories / انتهت مهلة التحليل؛ قلّل المنطقة أو الفئات"})
        except (ValueError, db.DatabaseUnavailable) as error:
            return dumps({"status": "not_available", "message": str(error)})
        result["study_area"] = S.study_area.copy()
        S.view["association"] = association.for_view(result)
        summary = {k: v for k, v in result.items()
                   if k not in ("points", "rules", "candidates", "study_area", "snapshot", "parameters")}
        summary["downloaded"] = str((result.get("snapshot") or {}).get("downloaded_at", ""))[:10]
        summary["rule_source"] = short_source(result.get("rule_source"))
        summary.update({"rule_count": len(result.get("rules", [])),
                        "rules": [rule_for_model(r) for r in sorted(result.get("rules", []), key=rule_order)[:8]],
                        "candidate_point_count": len(result.get("candidates", [])),
                        "note": "Rules learned from the big West Bank cities (rule_source) and applied to this "
                                "area: say so once, naming ONLY cities in rule_source.cities. Each business is a "
                                "basket of the categories mapped within radius_m of it, nearer ones weigh more "
                                "(IDW); every rule beat the same rule in 20 shuffles of the categories, and "
                                "times_chance = how many times its lift is above the shuffled lift. Say "
                                "'weighted confidence', never 'X% of businesses'. Use the numbers as given; "
                                "area_businesses_with_rule = businesses of THIS area with the whole rule in range. "
                                "Mapped OSM co-occurrence only; not causation, demand or profitability. "
                                "Missing mapped businesses may reflect incomplete mapping. Hairdressers include salons. "
                                "Density and the radius affect rules. Download time is not survey time. "
                                "The full map and evidence are available on the Associations page. "
                                + (GAZA_OSM_NOTE if in_gaza(S.study_area) else "")})
        log("helpers", "spatial_associations", {"categories": selected, "target": target,
                                              "radius_m": radius_m}, summary, started)
        return dumps(summary)

    # ------------------------------------------------------------ site finder (docs/site_selection_plan.md)
    async def association_for(business: str, radius_m: int | None) -> tuple[dict, int | None]:
        """The association analysis with `business` as target: 500 m radius first, 1,000 m when 500 m gives no
        rule for it. -> (analysis, the radius tried first when it was retried, else None)."""
        sizes = [radius_m] if radius_m else [500, 1000]
        analysis, retried = {}, None
        for size in sizes:
            analysis = await asyncio.to_thread(association.analyze, S.study_area["geometry"], list(CATEGORIES),
                                               size, target=business)
            if analysis.get("status") != "ok" or analysis.get("rules") or size == sizes[-1]:
                break
            retried = size
        return analysis, retried

    async def zoning_features(area: dict) -> tuple[list[dict] | None, str | None]:
        """Master-plan zones (GeoMOLG landuse; the local snapshot when the live service is closed).
        -> (features, None) or (None, why the zoning criterion is dropped)."""
        if in_gaza(area):
            return None, "gaza"
        if hub is not None and hub.status.get("arcgis") == "disabled":
            return None, "geomolg_unavailable"
        bbox = area["bbox"]
        started = time.time()
        res = await asyncio.to_thread(geomolg.features_in_box, "landuse", bbox)
        log("arcgis", "query features (GeoMOLG)", {"layer": "landuse", "bbox": [round(v, 4) for v in bbox]},
            {k: res[k] for k in ("status", "count", "truncated", "source", "reason", "error") if k in res}, started)
        if res.get("status") != "ok":
            return None, "geomolg_unavailable"
        return (None, "too_many_features") if res.get("truncated") else (res["features"], None)

    @tool
    async def site_finder(business: str, radius_m: Literal[500, 1000] | None = None) -> str:
        """Best places to OPEN a new business of one type in the study area, ranked (top 10 points).
        business: cafes, restaurants, hairdressers (includes salons), supermarkets, convenience, bakeries,
        banks, clothes, pharmacies. NOT for public schools, health centres or parks (use coverage_gap). Uses the
        spatial association rules (a point every 100 m must match a rule for the business, nearer categories
        count more, and have none within 100 m), then distance to competitors, main roads, master-plan zoning
        and building density. Leave radius_m empty (500 m, retried at 1 km).
        Example: «أين أفضل مكان لفتح مقهى في رام الله؟»"""
        if not S.study_area:
            return dumps(need_area())
        if business in PUBLIC_FACILITIES:
            return dumps({"status": "public_facility", "instruction":
                          "A public school, health centre or park is not a business: call coverage_gap instead "
                          "(areas far from the existing mapped facilities)."})
        if business not in CATEGORIES:
            return dumps({"status": "unknown_business", "known": list(CATEGORIES),
                          "instruction": "Pick the closest business type from the list, or ask the user."})
        area, started = S.study_area, time.time()
        try:
            analysis, retried = await association_for(business, radius_m)
        except QueryCanceled:
            return dumps({"status": "not_available", "message":
                          "Analysis timed out; reduce the area / انتهت مهلة التحليل؛ قلّل المنطقة"})
        except (ValueError, db.DatabaseUnavailable) as error:
            return dumps({"status": "not_available", "message": str(error)})
        size = analysis.get("radius_m")
        if analysis.get("status") != "ok" or not analysis.get("rules"):
            status = analysis.get("status") if analysis.get("status") != "ok" else "no_rules"
            messages = {
                "no_rules": "The big West Bank cities the rules are learned from have no association rule for "
                            "this business that beats chance (tried 500 m and 1 km radii), so no place can be ranked by the rules. "
                            "Say so; suggest exploring the rules on the Associations page.",
                "insufficient_data": "The study area is outside the business data coverage.",
                "data_required": "The business snapshot is not imported: give the load_command."}
            reply = {"status": status, "business": business, "radius_m": size,
                     "load_command": analysis.get("load_command"), "message": messages.get(status, "")}
            log("helpers", "site_finder", {"business": business, "radius_m": size}, reply, started)
            return dumps(reply)
        analysis["study_area"] = area.copy()
        S.view["association"] = association.for_view(analysis)   # the rules' evidence, on the Associations page
        points = site_selection.eligible_points(analysis)
        if not points:
            reply = {"status": "no_candidates", "business": business, "radius_m": size,
                     "message": "Rules exist, but every place matching them already has this business mapped "
                                "within 100 m. Say no candidate place was found by the rules; do not invent one."}
            log("helpers", "site_finder", {"business": business, "radius_m": size}, reply, started)
            return dumps(reply)
        dropped = {}
        try:
            roads = await asyncio.to_thread(built_data.saved, "roads", area["bbox"], None)
            buildings = await asyncio.to_thread(built_data.saved, "buildings", area["bbox"], None)
        except db.DatabaseUnavailable as error:
            return dumps({"status": "not_available", "message": str(error)})
        if not roads:
            dropped["roads"] = "not_loaded"
        if not buildings:
            dropped["buildings"] = "not_loaded"
        zones, why = await zoning_features(area)
        if why:
            dropped["zoning"] = why
        snapshot = analysis["snapshot"]
        try:
            measured = await asyncio.to_thread(site_selection.measure, points, business, snapshot["id"],
                                               roads and roads["fetch_key"], buildings and buildings["fetch_key"])
            zoning = await asyncio.to_thread(site_selection.measure_zoning, points, zones) if zones else None
            competitors = await asyncio.to_thread(site_selection.competitors_in, area["geometry"], business,
                                                  snapshot["id"])
        except QueryCanceled:
            return dumps({"status": "not_available", "message": "Measuring the places timed out; reduce the area"})
        except db.DatabaseUnavailable as error:
            return dumps({"status": "not_available", "message": str(error)})
        scored, dropped = site_selection.criteria(points, measured, zoning, dropped)
        site = {"id": int(time.time() * 1000), "target": business, "area": area_names(area),
                "radius_m": size, "retried_radius": retried, "sample_spacing_m": analysis.get("sample_spacing_m"),
                "downloaded": snapshot["downloaded_at"][:10], "dropped": dropped, "eligible_count": len(scored),
                "competitor_count": analysis["category_counts"].get(business, 0), "competitors": competitors,
                "rule_total": len(analysis["rules"]), "preset": site_selection.preset_for(business),
                "gaza": in_gaza(area),     # Gaza: PCBS population is a pre-war projection
                "rule_source": analysis.get("rule_source")}
        if area.get("kind") == "locality":
            population = await latest_population(area["locality"]["pcbs_code"])
            if population.get("status") == "ok":
                site["population"] = {k: population.get(k) for k in ("value", "year", "data_type", "source_title")}
        S.site_points = {site["id"]: scored}      # all scored points stay on the server (re-ranking)
        site_selection.apply_weights(site, scored, site["preset"], "preset")
        S.view["site"] = site
        S.view["table"] = site_selection.table_for(site)
        add_layer("area")
        S.view["layers"].append(site_selection.layer_for(site))
        top = [site_row_for_model(r, S.language) for r in site["ranking"][:MODEL_TOP_N]]
        reply = {"status": "ok", "business": business, "study_area": S.area_name(), "radius_m": size,
                 "retried_from_radius_m": retried, "candidate_points": len(scored),
                 "mapped_competitors_in_area": site["competitor_count"], "rules_for_business": site["rule_total"],
                 "rule_source": short_source(analysis.get("rule_source")),
                 "approximate_boundary": bool(S.study_area.get("approximate")),
                 "weights_used": site["effective_weights"], "dropped_criteria": dropped,
                 "top": top,       # population is shown in the panel and the report only: it is not scored
                 "note": "Rules learned from the big West Bank cities (rule_source) and applied here: say so once, "
                         "naming ONLY cities in rule_source.cities. If approximate_boundary: say the area is an "
                         "approximate 2 km circle, so some areas may be in a neighbouring locality. Use the numbers "
                         "as given. NEVER say or hint that a rule shows demand, customers or foot traffic; say e.g. "
                         "'pharmacies are often mapped near supermarkets'. Each place is a point; best rule = weighted "
                         "confidence x nearness of its categories (rule_within_m); times_chance = lift above "
                         "shuffled data. Score 0-100 = weighted "
                         "sum of rules (best rule strength), competition (farther from a mapped competitor = "
                         "better), roads (nearer a main road = better), zoning (master plan; commercial best), "
                         "buildings (mapped density). Dropped criteria: weight moved to the others; say which and why "
                         "(not_loaded = OSM buildings not downloaded here, NOT 'none exist'; gaza = no GeoMOLG in Gaza; "
                         "geomolg_unavailable; too_many_features = GeoMOLG download cut short; too_few_points). "
                         "neutral = criteria without data for that place. zone: commercial, dense_housing, low_housing "
                         "(or industry), other (not for shops); never call a housing zone commercial. label = evidence "
                         "strength: high = strong, medium, low = WEAK evidence (never call low strong). Name the top 3-5 by street with score, label and rule. Places to check on the "
                         "ground (MAPPED OSM data; not demand, rent, premises or profit). Hairdressers include "
                         "salons. Sliders under the answer change the weights. "
                         f"Snapshot downloaded {site['downloaded']}." + (GAZA_OSM_NOTE if in_gaza(area) else "")}
        log("helpers", "site_finder", {"business": business, "radius_m": size},
            {"status": "ok", "candidate_points": len(scored), "ranked": len(top), "dropped": dropped}, started)
        return dumps(reply)

    return [set_study_area, spatial_associations, site_finder, find_facilities, nearest_facilities, coverage_gap, built_up, buildings_near_road,
            fastest_route, facility_rates,
            locality_report, search_documents, geomolg_at_point, geomolg_in_area]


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
