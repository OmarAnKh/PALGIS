"""Answer report: a one-page HTML report of ONE question and its result, for meetings or as a record.

After every question the API saves a snapshot of the result (backend/main.py, `snapshot`):
the question, the answer, the study area, and what the app showed (map layers, table, chart,
PCBS figures, cited passages, tool steps). This file turns a snapshot into a self-contained page
(map and chart are PNG images), in Arabic or English, that can be printed or saved as PDF.

So the report follows the question: a question about schools gives a report about schools,
a question about roads gives a report about roads. If the answer built the locality report
(locality_report tool), that full report is shown under the question and the answer.
"""
import csv
import html
import re
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt

from backend import report as locality_report
from backend.report import COLORS, GOVERNORATES_EN, _plot_geom, _png, _polygons
from geo import palestine
from geo.business_categories import CATEGORIES
from geo.site_selection import ZONE_CLASS_NAMES

e = html.escape

# Every fixed text of the page, in both languages
LABELS = {
    "ar": {
        "page_title": "تقرير نتيجة سؤال – PalGIS", "title": "تقرير نتيجة سؤال",
        "prepared": "أُعدّ في {time} · PalGIS Assistant", "question": "السؤال", "answer": "الإجابة",
        "area": "منطقة الدراسة", "area_point": "نقطة ({lat}، {lon}) بنصف قطر {r} م", "area_drawn": "منطقة مرسومة",
        "area_none": "لم تُحدَّد منطقة دراسة", "approximate": " (حدود تقريبية)",
        "map": "الخريطة", "figures": "النتائج", "chart": "الرسم البياني", "pcbs": "أرقام الجهاز المركزي للإحصاء",
        "citations": "النصوص المستند إليها", "method": "كيف حصلنا على النتيجة", "sources": "المصادر والحدود",
        "page": "صفحة {p}", "article": "المادة {a}", "none": "لا توجد نتائج لعرضها.",
        "col_name": "الاسم", "col_type": "النوع", "col_distance": "المسافة", "col_indicator": "المؤشر",
        "col_value": "القيمة", "col_locality": "التجمع", "col_count": "العدد", "col_population": "السكان",
        "col_year": "السنة", "col_per_1000": "لكل 1000", "col_unit": "الوحدة", "col_type_data": "نوع البيانات",
        "col_source": "المصدر", "col_step": "الخطوة", "col_why": "لماذا؟", "col_result": "النتيجة", "metres": "{d} م",
        "unnamed": "بدون اسم", "more": "… و{n} صفاً آخر.",
        "nearest_title": "أقرب المرافق المسجّلة", "facilities_title": "المرافق المسجّلة في المنطقة",
        "gap_title": "فجوة التغطية ({d} م)", "rates_title": "المرافق لكل 1000 نسمة", "built_title": "المباني والطرق",
        "indicators": {
            "area_dunams": "مساحة المنطقة (دونم)", "gap_dunams": "المساحة الأبعد من {d} م (دونم)",
            "gap_percent": "نسبة الفجوة من المساحة (%)", "facilities_inside": "مرافق مسجّلة داخل المنطقة",
            "facilities_used": "مرافق مسجّلة مستخدمة في الحساب", "building_count": "عدد المباني المسجّلة",
            "footprint_dunams": "مساحة مسقط المباني (دونم)", "coverage_percent": "نسبة مسقط المباني من المساحة (%)",
            "road_km": "مجموع أطوال الطرق المسجّلة (كم)", "road_class": "طرق – {c} (كم)",
            "road_selected_km": "طول الجزء المستخدم من الطريق (كم)", "buffer_m": "المسافة حول الطريق (م)",
            "get_population": "عدد السكان", "population_change": "التغير السكاني",
            "get_census_indicator": "مؤشر تعداد 2017", "get_enrolment": "طلبة المرحلة الأساسية",
            "geomolg_building_count": "عدد المباني (وزارة الحكم المحلي – جيومولج)",
            "geomolg_footprint_dunams": "مساحة مسقط المباني – جيومولج (دونم)",
            "geomolg_coverage_percent": "نسبة مسقط المباني من المساحة – جيومولج (%)"},
        "roads": {"motorway": "طريق سريع", "trunk": "طريق رئيسي عابر", "primary": "رئيسي", "secondary": "ثانوي",
                  "tertiary": "فرعي", "unclassified": "غير مصنّف", "residential": "سكني",
                  "living_street": "شارع سكني مشترك", "service": "خدمة"},
        "osm": "بيانات الخريطة: © OpenStreetMap contributors (رخصة ODbL)، وقد تكون غير مكتملة («المسجّلة على الخريطة»).",
        "distances": "المسافات والمساحات خطّية محسوبة في PostGIS بنظام UTM 36N. 1 دونم = 1000 م².",
        "route_distances": "طول الطريق مقيس على الطرق المسجّلة (وليس خطاً مستقيماً) في PostGIS بنظام UTM 36N.",
        "guidance": "النتائج لدعم النقاش والمراجعة وليست قرارات تخطيطية.",
        "geomolg": "بيانات رسمية من وزارة الحكم المحلي – جيومولج (geomolg.ps)؛ المساحات والنسب محسوبة في PostGIS.",
        "geomolg_title": "{layer} – {area}", "geomolg_point_title": "بيانات وزارة الحكم المحلي عند النقطة",
        "col_class": "التصنيف", "col_dunams": "المساحة (دونم)", "col_percent": "النسبة (%)", "col_layer": "الطبقة",
        "col_field": "الحقل",
        "legend_area": "منطقة الدراسة", "legend_gap": "فجوة التغطية", "legend_served": "ضمن مسافة الخدمة",
        "legend_buildings": "المباني", "legend_roads": "الطرق", "legend_buffer": "المسافة حول الطريق",
        "legend_point": "النقطة المختارة", "growth": "التغير السكاني %",
        "locality_report": "التقرير الكامل للتجمع",
        "legend_localities": "التجمعات المذكورة في الإجابة", "legend_all": "تجمعات الجهاز المركزي للإحصاء",
        "legend_outline": "الضفة الغربية وقطاع غزة",
        "legend_route": "أسرع طريق", "legend_start": "البداية (A)", "legend_end": "النهاية (B)",
        "route_title": "أسرع طريق بالسيارة: {km} كم، حوالي {min} دقيقة (زمن تقديري)",
        "col_street": "الشارع", "col_km": "كم", "unnamed_road": "طريق بدون اسم",
        "route_limits": "زمن الطريق تقديري من سرعات معتادة لكل نوع طريق (pgRouting): لا يشمل الازدحام أو الإشارات "
                        "أو الحواجز، ولا يراعي الشوارع ذات الاتجاه الواحد.",
        # parts written by the AI model (backend/ai_report.py)
        "summary": "الملخص التنفيذي", "findings": "أبرز النتائج", "map_reading": "ماذا تُظهر الخريطة",
        "recommendations": "توصيات أولية للمراجعة", "original_answer": "إجابة المساعد كما ظهرت في المحادثة",
        "ai_note": "كتب نموذج الذكاء الاصطناعي {model} العنوان والملخص وأبرز النتائج ووصف الخريطة والتوصيات "
                   "اعتماداً فقط على السؤال والإجابة{image} والبيانات الواردة في هذا التقرير، وطوبقت كل الأرقام "
                   "مع البيانات.",
        "ai_image": " وصورة الخريطة", "ai_removed": " حُذفت {n} جملة لأنها تضمّنت أرقاماً غير موجودة في البيانات.",
        "ai_unavailable": "تعذّر إعداد النص بالذكاء الاصطناعي ({reason})، لذا يعرض التقرير الإجابة والبيانات فقط.",
        # site finder (geo/site_selection.py)
        "site_title": "أفضل الأماكن لفتح: {type} ({n} من {m} نقطة مطابقة، نصف قطر {d} م)",
        "col_rank": "#", "col_place": "المكان (أقرب شارع)", "col_score": "الدرجة /100", "col_evidence": "قوة الدليل",
        "col_rule": "أقوى قاعدة (الثقة الموزونة، × الصدفة)", "col_competitor": "أقرب منافس", "col_road": "طريق رئيسي",
        "col_zone": "التصنيف في المخطط", "col_buildings": "المباني (%)", "no_street": "بدون شارع مسمّى",
        "site_weights": "الأوزان المستخدمة", "site_user": "(عدّلها المستخدم بعد الإجابة)",
        "site_preset": "(الأوزان المقترحة لهذا النشاط)",
        "site_dropped": "لم يُستخدم «{c}»: {why}؛ وُزّع وزنه على المعايير الأخرى.",
        "site_retried": "لا توجد قاعدة عند نصف قطر {a} م، فاستُخدم {b} م.",
        "site_method": "كل نقطة (كل {s} م) سلّة بالأنشطة المسجّلة ضمن {r} م، والأقرب وزنه أكبر (عكس المسافة). "
                       "كل قاعدة تفوّقت على نفس القاعدة في 20 خلطاً عشوائياً للفئات؛ «× الصدفة» = كم مرة يزيد الرفع عن الخلط.",
        "site_criteria": {"rules": "قواعد الارتباط", "competition": "البعد عن المنافسين", "roads": "القرب من طريق رئيسي",
                          "zoning": "المخطط الهيكلي", "buildings": "كثافة المباني"},
        "site_drop": {"not_loaded": "لا توجد بيانات محمّلة لهذه المنطقة", "gaza": "جيومولج يغطي الضفة الغربية فقط",
                      "geomolg_unavailable": "جيومولج غير متاح حالياً",
                      "too_few_points": "البيانات متوفرة لعدد قليل جداً من الأماكن",
                      "too_many_features": "تحميل بيانات جيومولج لم يكتمل (عدد الأشكال كبير جداً)"},
        "site_source": "القواعد مستخرجة من الأنشطة المسجّلة في {n} مدن كبرى في الضفة الغربية: {cities}.",
        "site_population": "عدد السكان: {n} ({year}، إسقاطات الجهاز المركزي للإحصاء{prewar})؛ للسياق فقط، لا يدخل في الدرجة.",
        "site_prewar": "، إسقاط من قبل الحرب",
        "site_labels": {"high": "عالية", "medium": "متوسطة", "low": "منخفضة"},
        "legend_site": "مكان مرتب ({l})", "legend_competitor": "منافس مسجّل",
        "site_limits": "ترتيب الأماكن مبني على تواجد الأنشطة المسجّلة قرب بعضها في OpenStreetMap (قواعد الارتباط) والبعد "
                       "عن المنافسين والطرق الرئيسية والمخطط الهيكلي وكثافة المباني (ضمن 100 م): هي أماكن للتحقق منها "
                       "ميدانياً، وليست دليلاً على الطلب أو الإيجار أو توفر محل أو الربح. «?» = لا بيانات للمكان "
                       "(تُحسب متوسطة).",
        "ai_reasons": {"no_key": "لم يُضبط مفتاح Groq", "bad_key": "مفتاح Groq غير صالح",
                       "rate_limit": "تم تجاوز حدّ الاستخدام لدى Groq، أعد المحاولة بعد دقيقة",
                       "error": "تعذّر الاتصال بنموذج الذكاء الاصطناعي"},
    },
    "en": {
        "page_title": "Answer report – PalGIS", "title": "Answer report",
        "prepared": "Prepared {time} · PalGIS Assistant", "question": "Question", "answer": "Answer",
        "area": "Study area", "area_point": "Point ({lat}, {lon}), radius {r} m", "area_drawn": "Drawn area",
        "area_none": "No study area selected", "approximate": " (approximate boundary)",
        "map": "Map", "figures": "Results", "chart": "Chart", "pcbs": "PCBS figures",
        "citations": "Passages the answer is based on", "method": "How we got this result",
        "sources": "Sources and limitations",
        "page": "page {p}", "article": "article {a}", "none": "No results to show.",
        "col_name": "Name", "col_type": "Type", "col_distance": "Distance", "col_indicator": "Indicator",
        "col_value": "Value", "col_locality": "Locality", "col_count": "Count", "col_population": "Population",
        "col_year": "Year", "col_per_1000": "Per 1,000", "col_unit": "Unit", "col_type_data": "Data type",
        "col_source": "Source", "col_step": "Step", "col_why": "Why?", "col_result": "Result", "metres": "{d} m",
        "unnamed": "Unnamed", "more": "… and {n} more rows.",
        "nearest_title": "Nearest mapped facilities", "facilities_title": "Mapped facilities in the area",
        "gap_title": "Coverage gap ({d} m)", "rates_title": "Facilities per 1,000 residents",
        "built_title": "Buildings and roads",
        "indicators": {
            "area_dunams": "Study area (dunams)", "gap_dunams": "Area farther than {d} m (dunams)",
            "gap_percent": "Gap as % of the area", "facilities_inside": "Mapped facilities inside the area",
            "facilities_used": "Mapped facilities used in the calculation", "building_count": "Mapped buildings",
            "footprint_dunams": "Building footprint (dunams)", "coverage_percent": "Footprint as % of the area",
            "road_km": "Mapped roads, total (km)", "road_class": "Roads – {c} (km)",
            "road_selected_km": "Length of the selected road used (km)", "buffer_m": "Distance around the road (m)",
            "get_population": "Population", "population_change": "Population change",
            "get_census_indicator": "Census 2017 indicator", "get_enrolment": "Basic-stage students",
            "geomolg_building_count": "Buildings (Ministry of Local Government, GeoMOLG)",
            "geomolg_footprint_dunams": "Building footprint, GeoMOLG (dunams)",
            "geomolg_coverage_percent": "Footprint as % of the area, GeoMOLG"},
        "roads": {"motorway": "motorway", "trunk": "trunk road", "primary": "primary", "secondary": "secondary",
                  "tertiary": "tertiary", "unclassified": "unclassified", "residential": "residential",
                  "living_street": "living street", "service": "service"},
        "osm": "Map data: © OpenStreetMap contributors (ODbL licence); it may be incomplete (“mapped” features).",
        "distances": "Distances and areas are straight-line, measured in PostGIS in UTM 36N. 1 dunam = 1,000 m².",
        "route_distances": "The route length is measured along the mapped roads (not a straight line) in PostGIS, UTM 36N.",
        "guidance": "These results support discussion and review; they are not planning decisions.",
        "geomolg": "Official data of the Ministry of Local Government – GeoMOLG (geomolg.ps); areas and % measured "
                   "in PostGIS.",
        "geomolg_title": "{layer} – {area}", "geomolg_point_title": "Ministry of Local Government data at the point",
        "col_class": "Class", "col_dunams": "Area (dunams)", "col_percent": "%", "col_layer": "Layer",
        "col_field": "Field",
        "legend_area": "Study area", "legend_gap": "Coverage gap", "legend_served": "Within the service distance",
        "legend_buildings": "Buildings", "legend_roads": "Roads", "legend_buffer": "Distance around the road",
        "legend_point": "Chosen point", "growth": "Population change %",
        "locality_report": "Full locality report",
        "legend_localities": "Localities in the answer", "legend_all": "PCBS localities",
        "legend_outline": "West Bank and Gaza Strip",
        "legend_route": "Fastest route", "legend_start": "Start (A)", "legend_end": "End (B)",
        "route_title": "Fastest driving route: {km} km, about {min} minutes (estimated time)",
        "col_street": "Street", "col_km": "km", "unnamed_road": "Unnamed road",
        "route_limits": "The route time is an estimate from typical speeds per road class (pgRouting): no traffic, "
                        "traffic lights or checkpoints, and one-way streets are not considered.",
        # parts written by the AI model (backend/ai_report.py)
        "summary": "Executive summary", "findings": "Key findings", "map_reading": "What the map shows",
        "recommendations": "Preliminary recommendations for review",
        "original_answer": "The assistant's answer (as shown in the chat)",
        "ai_note": "The title, summary, key findings, map description and recommendations were written by the AI "
                   "model {model} using only the question, the answer{image} and the data in this report; every "
                   "figure was checked against the data.",
        "ai_image": ", the map image", "ai_removed": " {n} sentence(s) with figures not found in the data were removed.",
        "ai_unavailable": "The AI-written text is not available ({reason}), so the report shows the answer and the "
                          "data only.",
        # site finder (geo/site_selection.py)
        "site_title": "Best places to open: {type} ({n} of {m} matching points, {d} m radius)",
        "col_rank": "#", "col_place": "Place (nearest street)", "col_score": "Score /100", "col_evidence": "Evidence",
        "col_rule": "Best rule (weighted confidence, × chance)", "col_competitor": "Nearest competitor", "col_road": "Main road",
        "col_zone": "Master-plan zone", "col_buildings": "Buildings (%)", "no_street": "no named street",
        "site_weights": "Weights used", "site_user": "(changed by the user after the answer)",
        "site_preset": "(the preset for this business)",
        "site_dropped": "“{c}” not used: {why}; its weight was shared among the other criteria.",
        "site_retried": "No rule with a {a} m radius, so {b} m was used.",
        "site_method": "Each point (every {s} m) is a basket of the businesses mapped within {r} m, nearer ones weigh "
                       "more (inverse distance). Every rule beat the same rule in 20 random shuffles of the "
                       "categories; “× chance” = how many times its lift is above the shuffles.",
        "site_criteria": {"rules": "association rules", "competition": "away from competitors",
                          "roads": "near a main road", "zoning": "master-plan zoning", "buildings": "building density"},
        "site_drop": {"not_loaded": "no mapped data are loaded for this area", "gaza": "GeoMOLG covers the West Bank only",
                      "geomolg_unavailable": "GeoMOLG is not available right now",
                      "too_few_points": "there are data for too few of the places",
                      "too_many_features": "the GeoMOLG download was cut short (too many shapes)"},
        "site_source": "Rules learned from the mapped businesses of {n} big West Bank cities: {cities}.",
        "site_population": "Population: {n} ({year}, PCBS projection{prewar}); context only, not part of the score.",
        "site_prewar": ", pre-war",
        "site_labels": {"high": "high", "medium": "medium", "low": "low"},
        "legend_site": "Ranked place ({l})", "legend_competitor": "Mapped competitor",
        "site_limits": "The ranking uses mapped OpenStreetMap businesses found near each other (association rules), "
                       "distance to competitors and main roads, master-plan zoning and building density (within "
                       "100 m): these are places to check on the ground, not evidence of demand, rent, available "
                       "premises or profit. “?” = no data for the place (counted as average).",
        "ai_reasons": {"no_key": "no Groq key is set", "bad_key": "the Groq key is not valid",
                       "rate_limit": "the Groq usage limit was reached; try again in a minute",
                       "error": "the AI model could not be reached"},
    },
}
LOCALITIES_CSV = Path(__file__).resolve().parent.parent / "pcbs_server" / "data" / "localities.csv"
TYPE_NAMES = {"ar": locality_report.LABELS["ar"]["types"], "en": locality_report.LABELS["en"]["types"]}
DATA_TYPES = {lang: locality_report.LABELS[lang]["data_types"] for lang in ("ar", "en")}
MAX_ROWS = 25
# classes of an official GeoMOLG layer (same colours and order as the app's map)
SITE_COLORS = {"high": "#15803d", "medium": "#b45309", "low": "#6b7280"}   # same as the app (index.css)
CLASS_COLORS = ["#1b9e77", "#d95f02", "#7570b3", "#e7298a", "#66a61e", "#e6ab02", "#a6761d", "#1f78b4",
                "#b15928", "#6a3d9a", "#999999"]


# ------------------------------------------------------------------ small helpers
def _pick(lang: str, ar: str, en: str) -> str:
    return (en or ar) if lang == "en" else (ar or en)


def markdown_to_html(text: str) -> str:
    """The answer's simple Markdown (bold, bullet lists, line breaks) as safe HTML."""
    out, in_list = [], False
    for line in (text or "").splitlines():
        line = e(line.strip())
        line = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)
        if re.match(r"^[-*•] ", line):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{line[2:]}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        out.append(f"<p>{line}</p>" if line else "")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def _table(headers: list[str], rows: list[list], L: dict) -> str:
    if not rows:
        return f"<p class='small'>{e(L['none'])}</p>"
    head = "".join(f"<th>{e(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{e(str(c) if c is not None else '')}</td>" for c in r) + "</tr>"
                   for r in rows[:MAX_ROWS])
    more = f"<p class='small'>{e(L['more'].format(n=len(rows) - MAX_ROWS))}</p>" if len(rows) > MAX_ROWS else ""
    return f"<table><tr>{head}</tr>{body}</table>{more}"


def _geometries(obj):
    """Every geometry inside a GeoJSON Feature, FeatureCollection or geometry."""
    if not obj:
        return
    if obj.get("type") == "FeatureCollection":
        for f in obj.get("features", []):
            yield from _geometries(f)
    elif obj.get("type") == "Feature":
        yield from _geometries(obj.get("geometry"))
    elif obj.get("type") == "GeometryCollection":
        for g in obj.get("geometries", []):
            yield from _geometries(g)
    else:
        yield obj


def _lines(geom: dict):
    if geom["type"] == "LineString":
        yield geom["coordinates"]
    elif geom["type"] == "MultiLineString":
        yield from geom["coordinates"]


# ------------------------------------------------------------------ map and chart
def _localities() -> list[dict]:
    with open(LOCALITIES_CSV, encoding="utf-8-sig") as f:
        return [{**r, "lat": float(r["lat"]), "lon": float(r["lon"])} for r in csv.DictReader(f)]


def _outline_rings() -> list[list]:
    """The West Bank and Gaza outlines as lists of [lon, lat] rings (empty if PostGIS is down)."""
    try:
        geom = palestine.outline()
    except Exception:   # no database: the map still shows the locality points
        return []
    polygons = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return [ring for polygon in polygons for ring in polygon[:1]]   # outer rings only


def overview_map(snap: dict, lang: str) -> str:
    """For an answer with nothing on the map (PCBS figures, documents...): the localities the answer is
    about (from its PCBS rows) on the outline of Palestine, or all PCBS localities, so every report has a map."""
    L, places = LABELS[lang], _localities()
    codes = {s.get("pcbs_code") for s in snap["view"].get("stats") or []}
    chosen = [p for p in places if p["pcbs_code"] in codes]
    fig, ax = plt.subplots(figsize=(6.2, 4.8))
    for i, ring in enumerate(_outline_rings()):
        ax.plot([c[0] for c in ring], [c[1] for c in ring], color="#777", linewidth=0.8, zorder=2,
                label=L["legend_outline"] if i == 0 else None)
    ax.scatter([p["lon"] for p in places], [p["lat"] for p in places], s=4, color="#9aa7b8", zorder=3,
               label=None if chosen else L["legend_all"])
    if chosen:
        ax.scatter([p["lon"] for p in chosen], [p["lat"] for p in chosen], s=90, color="#1f5fbf",
                   edgecolors="white", zorder=4, label=L["legend_localities"])
        for p in chosen:
            ax.annotate(_pick(lang, p["name_ar"], p["name_en"]), (p["lon"], p["lat"]), fontsize=8,
                        ha="center", va="bottom", xytext=(0, 9), textcoords="offset points")
    frame = chosen or places
    lons, lats = [p["lon"] for p in frame], [p["lat"] for p in frame]
    pad = 0.05   # degrees around the points
    ax.set_xlim(min(lons) - pad, max(lons) + pad), ax.set_ylim(min(lats) - pad, max(lats) + pad)
    ax.set_aspect(1 / 0.848)
    ax.set_xticks([]), ax.set_yticks([])
    ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.02), frameon=False)
    ax.text(0.99, 0.01, "PCBS locality centres", transform=ax.transAxes, fontsize=6, ha="right", color="#444")
    return _png(fig)


def _frame(ax, min_span: float = 0.04) -> None:
    """Zoom out around what is drawn: at least min_span degrees wide and high, plus 30% margins."""
    ax.relim()
    ax.autoscale()
    (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, h = max(x1 - x0, min_span) * 1.3, max(y1 - y0, min_span) * 1.3
    ax.set_xlim(cx - w / 2, cx + w / 2), ax.set_ylim(cy - h / 2, cy + h / 2)


def map_image(snap: dict, lang: str) -> str:
    """The map the user saw for this answer, as a PNG (matplotlib). Always returns a map."""
    L = LABELS[lang]
    layers, area = snap["view"].get("layers", []), snap.get("study_area")
    if not layers and (not area or not snap.get("new_map", True)):
        # this answer drew nothing on the map: show the localities it is about, not an older result
        return overview_map(snap, lang)
    fig, ax = plt.subplots(figsize=(6.2, 4.8))
    for layer in layers:
        kind = layer["kind"]
        if kind == "served":
            _plot_geom(ax, layer.get("geojson"), color="#2e9e44", alpha=0.18, lw=0)
            ax.fill([], [], color="#2e9e44", alpha=0.3, label=L["legend_served"])   # one legend entry
        elif kind == "gap":
            _plot_geom(ax, layer.get("geojson"), color="#d62728", alpha=0.45, lw=0)
            ax.fill([], [], color="#d62728", alpha=0.45, label=L["legend_gap"])
        elif kind == "buffer":
            _plot_geom(ax, layer.get("geojson"), facecolor="none", edgecolor="#7a3db8", lw=1.2, ls="--")
            ax.plot([], [], color="#7a3db8", ls="--", label=L["legend_buffer"])
        elif kind == "buildings":
            for g in _geometries(layer.get("geojson")):
                _plot_geom(ax, g, color="#a08c78", alpha=0.7, lw=0)
            ax.fill([], [], color="#a08c78", alpha=0.7, label=L["legend_buildings"])
        elif kind == "roads":
            for g in _geometries(layer.get("geojson")):
                for line in _lines(g):
                    ax.plot([p[0] for p in line], [p[1] for p in line], color="#e07b00", lw=1)
            ax.plot([], [], color="#e07b00", label=L["legend_roads"])
        elif kind == "facilities" and layer.get("features"):
            t = layer["facility_type"]
            ax.scatter([f["lon"] for f in layer["features"]], [f["lat"] for f in layer["features"]], s=18,
                       color=COLORS[t], edgecolors="white", linewidths=0.5, zorder=4, label=TYPE_NAMES[lang][t])
        elif kind == "point":
            ax.scatter([layer["lon"]], [layer["lat"]], s=50, color="#ffd400", edgecolors="black", zorder=5,
                       label=L["legend_point"])
        elif kind == "population_change":
            for f in layer["features"]:
                ax.scatter([f["lon"]], [f["lat"]], s=80 + 20 * abs(f["percent"]), color="#7a3db8", alpha=0.6,
                           zorder=4)
                # name and number on separate lines, so Arabic text never moves the "%" sign
                label = _pick(lang, f["name"], f["name_en"]) + "\n" + f"{f['percent']:+.2f} %"
                ax.annotate(label, (f["lon"], f["lat"]),
                            fontsize=7, ha="center", va="bottom", xytext=(0, 10), textcoords="offset points")
        elif kind == "geomolg":
            # official GeoMOLG layer: one colour per class (class_index = row of the table)
            for f in (layer.get("geojson") or {}).get("features", []):
                color = CLASS_COLORS[f["properties"].get("class_index", 0) % len(CLASS_COLORS)]
                if f["geometry"]["type"] in ("Point", "MultiPoint"):
                    points = [f["geometry"]["coordinates"]] if f["geometry"]["type"] == "Point" \
                        else f["geometry"]["coordinates"]
                    ax.scatter([p[0] for p in points], [p[1] for p in points], s=16, color=color,
                               edgecolors="white", linewidths=0.5, zorder=4)
                else:
                    _plot_geom(ax, f["geometry"], color=color, alpha=0.45, lw=0)
                    for line in _lines(f["geometry"]):
                        ax.plot([p[0] for p in line], [p[1] for p in line], color=color, lw=1.5)
            for i, c in enumerate(layer.get("classes", [])[:6]):     # legend: the biggest classes
                ax.fill([], [], color=CLASS_COLORS[i % len(CLASS_COLORS)], alpha=0.6,
                        label=_pick(lang, c["category"], c["category_en"]))
        elif kind == "site":
            # site finder: ranked points coloured by evidence label, numbered; competitors as small dark dots
            for f in (layer.get("geojson") or {}).get("features", []):
                p = f["properties"]
                ax.scatter([p["lon"]], [p["lat"]], s=140, color=SITE_COLORS.get(p["label"], "#6b7280"), alpha=0.8,
                           edgecolors="white", linewidths=0.8, zorder=7)
                ax.annotate(str(p["rank"]), (p["lon"], p["lat"]), fontsize=7, fontweight="bold", ha="center",
                            va="center", zorder=8)
            for label_key, color in SITE_COLORS.items():
                ax.scatter([], [], s=60, color=color, alpha=0.8,
                           label=L["legend_site"].format(l=L["site_labels"][label_key]))
            competitors = layer.get("competitors") or []
            if competitors:
                ax.scatter([c["lon"] for c in competitors], [c["lat"] for c in competitors], s=8, color="#3b3b3b",
                           zorder=5, label=L["legend_competitor"])
        elif kind == "route":
            for g in _geometries(layer.get("geojson")):
                for line in _lines(g):
                    ax.plot([p[0] for p in line], [p[1] for p in line], color="#0b57d0", lw=3, zorder=6)
            ax.plot([], [], color="#0b57d0", lw=3, label=L["legend_route"])
            for end, color, label in (("start", "#2e9e44", L["legend_start"]), ("end", "#d62728", L["legend_end"])):
                if layer.get(end):
                    ax.scatter([layer[end]["lon"]], [layer[end]["lat"]], s=60, color=color, edgecolors="black",
                               zorder=7, label=label)
    has_route = any(x["kind"] == "route" for x in layers)
    if area:
        for rings in _polygons(area["geometry"]):
            ax.plot([p[0] for p in rings[0]], [p[1] for p in rings[0]], color="#1f5fbf", lw=2)
        ax.plot([], [], color="#1f5fbf", label=L["legend_area"])
        if area["kind"] == "point" and not any(x["kind"] == "point" for x in layers):
            ax.scatter([area["point"][1]], [area["point"][0]], s=50, color="#ffd400", edgecolors="black", zorder=5)
    if area and not has_route:
        b = area["bbox"]          # [min_lat, min_lon, max_lat, max_lon]
        pad_x, pad_y = (b[3] - b[1]) * 0.08 + 0.001, (b[2] - b[0]) * 0.08 + 0.001
        ax.set_xlim(b[1] - pad_x, b[3] + pad_x), ax.set_ylim(b[0] - pad_y, b[2] + pad_y)
    else:                          # no study area, or a route (may leave the area): frame everything drawn
        _frame(ax, min_span=0.01 if has_route else 0.04)
    ax.set_aspect(1 / 0.848)       # cos(32°): keeps shapes right at this latitude
    ax.set_xticks([]), ax.set_yticks([])
    # the key goes under the map, so it never hides part of the result
    ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=3, frameon=False)
    credit = "Data © OpenStreetMap contributors" + (" · GeoMOLG" if any(x["kind"] == "geomolg" for x in layers)
                                                     else "")
    ax.text(0.99, 0.01, credit, transform=ax.transAxes, fontsize=6,
            ha="right", va="bottom", color="#444")
    return _png(fig)


def chart_image(snap: dict, lang: str) -> str | None:
    """The answer's chart (population trend, rates or population change), as a PNG."""
    chart = snap["view"].get("chart")
    if not chart or not chart.get("rows"):
        return None
    L, rows = LABELS[lang], chart["rows"]
    fig, ax = plt.subplots(figsize=(5.2, 2.8))
    if chart["kind"] == "population":
        ax.plot([r["year"] for r in rows], [r["population"] for r in rows], marker="o", color="#1f4e8c")
        ax.set_xticks([r["year"] for r in rows])
        ax.set_ylabel(L["col_population"], fontsize=8)
    elif chart["kind"] == "rates":
        labels = [f"{_pick(lang, r['locality_ar'], r['locality_en'])} – {TYPE_NAMES[lang][r['type']]}" for r in rows]
        ax.barh(labels, [r["per_1000"] or 0 for r in rows], color=[COLORS[r["type"]] for r in rows])
        ax.set_xlabel(L["col_per_1000"], fontsize=8)
    elif chart["kind"] == "population_change":
        ax.bar([r["locality"] for r in rows], [r["percent"] for r in rows], color="#7a3db8")
        ax.set_ylabel(L["growth"], fontsize=8)
    else:
        plt.close(fig)
        return None
    ax.tick_params(labelsize=7)
    ax.grid(alpha=0.3)
    return _png(fig)


# ------------------------------------------------------------------ tables
def results_table(snap: dict, lang: str) -> str:
    """The app's results table for this answer, with headings in the report language."""
    table, L = snap["view"].get("table"), LABELS[lang]
    if not table:
        return ""
    kind, ind = table["kind"], L["indicators"]
    if kind in ("facilities", "nearest"):
        rows = [[_pick(lang, r["name"], r["name_en"]) or L["unnamed"], TYPE_NAMES[lang][r["type"]],
                 L["metres"].format(d=r["distance_m"]) if r.get("distance_m") is not None else ""]
                for r in table["rows"]]
        title = L["nearest_title"] if kind == "nearest" else L["facilities_title"]
        return f"<h3>{e(title)}</h3>" + _table([L["col_name"], L["col_type"], L["col_distance"]], rows, L)
    if kind in ("gap", "built_up"):
        def name(r):
            if r["indicator"] == "road_class":
                return ind["road_class"].format(c=L["roads"].get(r.get("road_class"), r.get("road_class")))
            return ind.get(r["indicator"], r["indicator"]).format(d=table.get("distance_m", ""))
        rows = [[name(r), r["value"]] for r in table["rows"]]
        title = L["gap_title"].format(d=table["distance_m"]) if kind == "gap" else L["built_title"]
        return f"<h3>{e(title)}</h3>" + _table([L["col_indicator"], L["col_value"]], rows, L)
    if kind == "route":
        rows = [[i, _pick(lang, r["name"], r["name_en"]) or L["unnamed_road"], r["km"]]
                for i, r in enumerate(table["rows"], 1)]
        title = L["route_title"].format(km=table["distance_km"], min=table["minutes"])
        return f"<h3>{e(title)}</h3>" + _table([L["col_step"], L["col_street"], L["col_km"]], rows, L)
    if kind == "rates":
        rows = [[_pick(lang, r["locality_ar"], r["locality_en"]), TYPE_NAMES[lang][r["type"]], r["count"],
                 f"{r['population']:,}" if r.get("population") else "", r.get("population_year"), r["per_1000"]]
                for r in table["rows"]]
        return f"<h3>{e(L['rates_title'])}</h3>" + _table(
            [L["col_locality"], L["col_type"], L["col_count"], L["col_population"], L["col_year"],
             L["col_per_1000"]], rows, L)
    if kind == "geomolg":
        polygons = table["geometry"] == "polygon"
        rows = [[_pick(lang, r["category"], r["category_en"])]
                + ([r.get("dunams"), r.get("percent"), r["count"]] if polygons else [r["count"]])
                for r in table["rows"]]
        title = L["geomolg_title"].format(layer=_pick(lang, table["layer_name"]["name_ar"],
                                                      table["layer_name"]["name_en"]),
                                          area=_pick(lang, table["area"]["name_ar"], table["area"]["name_en"]))
        headers = [L["col_class"]] + ([L["col_dunams"], L["col_percent"], L["col_count"]] if polygons
                                      else [L["col_count"]])
        return f"<h3>{e(title)}</h3>" + _table(headers, rows, L)
    if kind == "site":
        return site_table(table, lang)
    if kind == "geomolg_point":
        rows = [[_pick(lang, r["name_ar"], r["name_en"]), r["field"], r["value"]] for r in table["rows"]]
        return f"<h3>{e(L['geomolg_point_title'])}</h3>" + _table(
            [L["col_layer"], L["col_field"], L["col_value"]], rows, L)
    return ""


def site_table(table: dict, lang: str) -> str:
    """The site finder's ranked areas, with the weights used and the criteria left out."""
    L = LABELS[lang]
    business = _business_name(lang)

    def cell(r: dict, criterion: str, text) -> str:
        if criterion in (table.get("dropped") or {}):
            return "—"
        return "?" if criterion in r.get("neutral", []) else text

    def zone(r: dict) -> str:
        if not r.get("main_zone"):
            return "—"
        name = ZONE_CLASS_NAMES.get(r.get("zone_class"), {}).get(lang, "")
        return r["main_zone"] if lang == "ar" else f"{name} ({r['main_zone']})"

    rows = [[r["rank"], (_pick(lang, r.get("street") or "", r.get("street_en") or "") or L["no_street"])
             + (f" ({r['lat']}, {r['lon']})" if r.get("lat") is not None else ""),
             r["score"], L["site_labels"].get(r["label"], r["label"]),
             f"{' + '.join(business(a) for a in r['antecedent'])} ⇒ {business(table['target'])} "
             f"({round(100 * r['confidence'])}%" + (f", ×{r['times_chance']}" if r.get("times_chance") else "") + ")",
             L["metres"].format(d=r["competitor_m"]) if r.get("competitor_m") is not None else "—",
             cell(r, "roads", L["metres"].format(d=r["road_m"]) if r.get("road_m") is not None else "—"),
             cell(r, "zoning", zone(r)), cell(r, "buildings", r.get("building_percent"))]
            for r in table["rows"]]
    title = L["site_title"].format(type=business(table["target"]), n=len(rows), m=table.get("eligible_count", ""),
                                   d=table.get("radius_m", ""))
    weights = table.get("effective_weights") or {}
    used = " · ".join(f"{L['site_criteria'][c]} {round(100 * w)}%" for c, w in weights.items() if w)
    notes = [f"{L['site_weights']} {L['site_user'] if table.get('weights_source') == 'user' else L['site_preset']}: "
             f"{used}", L["site_method"].format(s=table.get("sample_spacing_m") or 100, r=table.get("radius_m", ""))]
    source = table.get("rule_source") or {}
    if source.get("kind") == "cities":
        names = (", " if lang == "en" else "، ").join(_pick(lang, c["name"], c["name_en"]) for c in source["cities"])
        notes.append(L["site_source"].format(n=len(source["cities"]), cities=names))
    population = table.get("population")
    if population and population.get("value") is not None:
        notes.append(L["site_population"].format(n=f"{population['value']:,}", year=population.get("year", ""),
                                                 prewar=L["site_prewar"] if table.get("gaza") else ""))
    if table.get("retried_radius"):
        notes.append(L["site_retried"].format(a=table["retried_radius"], b=table.get("radius_m")))
    for c, why in (table.get("dropped") or {}).items():
        notes.append(L["site_dropped"].format(c=L["site_criteria"].get(c, c), why=L["site_drop"].get(why, why)))
    return (f"<h3>{e(title)}</h3>" + "".join(f"<p class='small'>{e(n)}</p>" for n in notes)
            + _table([L["col_rank"], L["col_place"], L["col_score"], L["col_evidence"], L["col_rule"],
                      L["col_competitor"], L["col_road"], L["col_zone"], L["col_buildings"]], rows, L))


def _business_name(lang: str):
    """Business category key -> its name in the report language (geo/business_categories.py)."""
    def name(key: str) -> str:
        en, ar, _ = CATEGORIES.get(key, (key, key, None))
        return en if lang == "en" else ar
    return name


def pcbs_table(snap: dict, lang: str) -> str:
    stats, L = snap["view"].get("stats") or [], LABELS[lang]
    if not stats:
        return ""
    rows = [[L["indicators"].get(s["indicator"], s["indicator"]), s["locality"], s["value"], s["unit"], s["year"],
             DATA_TYPES[lang].get(s["data_type"], s["data_type"]), s["source"]] for s in stats]
    return f"<h3>{e(L['pcbs'])}</h3>" + _table(
        [L["col_indicator"], L["col_locality"], L["col_value"], L["col_unit"], L["col_year"], L["col_type_data"],
         L["col_source"]], rows, L)


def citations_block(snap: dict, lang: str) -> str:
    cites, L = snap["view"].get("citations") or [], LABELS[lang]
    if not cites:
        return ""
    items = []
    for c in cites:
        where = L["page"].format(p=c.get("page", "")) + (f" – {L['article'].format(a=c['article'])}"
                                                        if c.get("article") else "")
        text = " ".join(str(c.get("text", "")).split()[:60])
        items.append(f"<li><b>{e(_pick(lang, c.get('title_ar', ''), c.get('title_en', '')))}</b> – {e(where)}"
                     f"<div class='quote' dir='rtl'>{e(text)}…</div></li>")
    return f"<h3>{e(L['citations'])}</h3><ul>{''.join(items)}</ul>"


def method_block(snap: dict, lang: str) -> str:
    L = LABELS[lang]
    rows = []
    for s in snap.get("tool_log", []):
        step = _pick(lang, s.get("step_ar", ""), s.get("step_en", "")) or s["tool"]
        # the model's reason (in the answer's language) or the fixed one (agent/tool_reasons.py)
        why = s.get("reason") if s.get("reason") and snap.get("language", lang) == lang else ""
        why = why or _pick(lang, s.get("why_ar", ""), s.get("why_en", ""))
        rows.append([f"{step} ({s['server']} · {s['tool']})", why, str(s.get("result", ""))[:140]])
    if not rows:
        return ""
    return f"<h3>{e(L['method'])}</h3>" + _table([L["col_step"], L["col_why"], L["col_result"]], rows, L)


def area_text(area: dict | None, lang: str) -> str:
    L = LABELS[lang]
    if not area:
        return L["area_none"]
    if area["kind"] == "point":
        return L["area_point"].format(lat=f"{area['point'][0]:.5f}", lon=f"{area['point'][1]:.5f}",
                                      r=area.get("radius_m"))
    if area["kind"] == "polygon":
        return L["area_drawn"]
    name = _pick(lang, area["name"], area.get("name_en", ""))
    governorate = (area.get("locality") or {}).get("governorate", "")
    if lang == "en":
        governorate = GOVERNORATES_EN.get(governorate, governorate)
    return f"{name} – {governorate}" + (L["approximate"] if area.get("approximate") else "")


# ------------------------------------------------------------------ the page
STYLE = """
 @page { size: A4; margin: 12mm; }
 body { font-family: 'Noto Naskh Arabic', 'Segoe UI', Tahoma, Arial, sans-serif; color:#222; margin:0; padding:14px;
        font-size:12.5px; }
 h1 { font-size:20px; margin:0 0 2px; } .sub { color:#555; margin-bottom:8px; }
 h3 { margin:10px 0 4px; font-size:14px; }
 .qa { border:1px solid #d5e0ee; background:#f2f6fb; border-radius:6px; padding:8px 12px; margin:6px 0; }
 .qa .label { font-size:11px; color:#1f4e8c; font-weight:700; }
 .qa p { margin:3px 0; }
 .grid { display:grid; grid-template-columns: 1.2fr 1fr; gap:10px; align-items:start; }
 img { max-width:100%; } table { width:100%; border-collapse:collapse; font-size:11px; }
 td, th { border-bottom:1px solid #e3e3e3; padding:2px 4px; text-align:start; vertical-align:top; }
 .box { background:#f7f7f7; border:1px solid #ddd; border-radius:6px; padding:6px 10px; font-size:11px; }
 .small { font-size:10.5px; color:#555; } .quote { color:#444; font-size:11px; margin:2px 0 6px; }
 .break { page-break-before: always; }
 .solo { max-width: 640px; margin: 0 auto; } img.map { border:1px solid #ddd; border-radius:6px; }
 .kicker { font-size:11px; color:#1f4e8c; font-weight:700; text-transform:uppercase; letter-spacing:.03em; }
 .summary { font-size:13.5px; line-height:1.7; margin:2px 0 6px; }
 .reading { font-size:12px; line-height:1.6; margin:4px 0; }
 li { margin-bottom:3px; line-height:1.6; }
 .ai-note { font-size:10.5px; color:#555; border-top:1px solid #ddd; margin-top:10px; padding-top:6px; }
 .ai-note.warn { color:#92400e; background:#fef3c7; border:1px solid #f5c84c; border-radius:6px; padding:6px 10px; }
"""


def ai_note(ai: dict, lang: str) -> str:
    """One line under the report saying what the AI model wrote (or why it could not)."""
    L = LABELS[lang]
    if ai["status"] != "ok":
        reason = L["ai_reasons"].get(ai.get("reason", "error"), L["ai_reasons"]["error"])
        return f"<p class='ai-note warn'>{e(L['ai_unavailable'].format(reason=reason))}</p>"
    text = L["ai_note"].format(model=ai["model"], image=L["ai_image"] if ai["used_image"] else "")
    if ai["removed"]:
        text += L["ai_removed"].format(n=ai["removed"])
    return f"<p class='ai-note'>{e(text)}</p>"


def _items(items: list[str], tag: str = "ul") -> str:
    return f"<{tag}>" + "".join(f"<li>{e(x)}</li>" for x in items) + f"</{tag}>"


def render_html(snap: dict, lang: str = "ar", ai: dict | None = None) -> str:
    """The answer report page as one HTML string.
    `ai` = the sections written by the AI model (backend/ai_report.write_report), or None for a report
    from the data only. When the AI text is there it leads the page (summary, findings, what the map
    shows, recommendations) and the assistant's original answer follows the data."""
    L = LABELS[lang]
    written = ai if ai and ai["status"] == "ok" else None
    direction = "rtl" if lang == "ar" else "ltr"
    created = datetime.fromisoformat(snap["created"]).strftime("%Y-%m-%d %H:%M")
    used_osm = any(s["server"] == "osm" or "facilit" in s["tool"] for s in snap.get("tool_log", []))
    map_png, chart_png = map_image(snap, lang), chart_image(snap, lang)
    # the map is always there: next to the chart if there is one, otherwise full width
    reading = (f"<p class='reading'><b>{e(L['map_reading'])}:</b> {e(written['map_reading'])}</p>"
               if written and written["map_reading"] else "")
    map_html = f"<h3>{e(L['map'])}</h3><img class='map' src='{map_png}' alt='map'>{reading}"
    if chart_png:
        visuals = (f"<div class='grid'><div>{map_html}</div>"
                   f"<div><h3>{e(L['chart'])}</h3><img src='{chart_png}' alt='chart'></div></div>")
    else:
        visuals = f"<div class='solo'>{map_html}</div>"
    has_route = any(x["kind"] == "route" for x in snap["view"].get("layers", []))
    sources = [L["route_distances"] if has_route else L["distances"], L["guidance"]]
    if has_route:
        sources.insert(0, L["route_limits"])
    if used_osm:
        sources.insert(0, L["osm"])
    if any(s["server"] == "arcgis" for s in snap.get("tool_log", [])):
        sources.insert(0, L["geomolg"])
    if snap["view"].get("site"):
        sources.insert(0, L["site_limits"])
    if written:
        sources = written["data_notes"] + sources       # the notes that matter for THIS result first
    pcbs_sources = sorted({(s["source"], s["url"]) for s in snap["view"].get("stats") or [] if s.get("source")})
    source_items = "".join(f"<li>{e(t)}</li>" for t in sources) + "".join(
        f"<li>PCBS: {e(t)} – <a href='{e(u)}'>{e(u)}</a></li>" for t, u in pcbs_sources)
    full_report = ""
    if snap.get("locality_report"):
        page = locality_report.render_html(snap["locality_report"], lang)
        body = page[page.index("<body>") + 6:page.index("</body>")]
        full_report = f"<div class='break'></div><h3>{e(L['locality_report'])}</h3>{body}"

    question = (f"<div class='qa'><div class='label'>{e(L['question'])}</div>"
                f"<p dir='auto'><b>{e(snap['question'])}</b></p></div>")
    answer_box = (f"<div class='qa'><div class='label'>{e(L['original_answer'] if written else L['answer'])}</div>"
                  f"<div dir='auto'>{markdown_to_html(snap['answer'])}</div></div>")
    if written:
        title = f"<div class='kicker'>{e(L['title'])}</div><h1>{e(written['title'] or L['title'])}</h1>"
        intro = (f"<h3>{e(L['summary'])}</h3><p class='summary'>{e(written['summary'])}</p>"
                 + (f"<h3>{e(L['findings'])}</h3>{_items(written['key_findings'])}" if written["key_findings"]
                    else ""))
        recommendations = (f"<h3>{e(L['recommendations'])}</h3>{_items(written['recommendations'], 'ol')}"
                           if written["recommendations"] else "")
        answer_top, answer_end = "", answer_box
    else:
        title, intro, recommendations = f"<h1>{e(L['title'])}</h1>", "", ""
        answer_top, answer_end = answer_box, ""
    note = ai_note(ai, lang) if ai else ""
    return f"""<!DOCTYPE html><html lang="{lang}" dir="{direction}"><head><meta charset="utf-8">
<title>{e(L['page_title'])}</title><style>{STYLE}
 .tiles {{ display:grid; grid-template-columns: repeat(4, 1fr); gap:6px; margin:8px 0; }}
 .tile {{ background:#f2f6fb; border:1px solid #d5e0ee; border-radius:6px; padding:6px; text-align:center; }}
 .tile .v {{ font-size:18px; font-weight:700; color:#1f4e8c; }} .tile .l {{ font-size:11px; color:#444; }}
</style></head><body>
{title}
<div class="sub">{e(L['prepared'].format(time=created))} · {e(L['area'])}: {e(area_text(snap.get('study_area'), lang))}</div>
{note if ai and not written else ''}
{question}
{answer_top}
{intro}
{visuals}
{results_table(snap, lang)}
{pcbs_table(snap, lang)}
{recommendations}
{citations_block(snap, lang)}
{answer_end}
{method_block(snap, lang)}
<h3>{e(L['sources'])}</h3><div class="box"><ul>{source_items}</ul></div>
{note if written else ''}
{full_report}
</body></html>"""
