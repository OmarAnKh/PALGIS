"""One-page locality report as HTML, in Arabic or English.

The map snapshot and the chart are PNG images made with matplotlib, so the page is
self-contained and prints on one A4 page (use the browser's "Print -> Save as PDF").
`r` is the report dict made by the locality_report tool (agent/tools.py, build_report).
"""
import base64
import csv
import html
import io
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import PathPatch  # noqa: E402
from matplotlib.path import Path as DrawPath  # noqa: E402

from agent.osm_data import NAMES_AR, NAMES_EN  # noqa: E402

COLORS = {"schools": "#1f77b4", "health": "#d62728", "pharmacies": "#2ca02c", "parks": "#2d6a2d"}
# Arabic governorate name -> English (the 16 governorates in pcbs_server/data/governorates.csv)
with open(Path(__file__).resolve().parent.parent / "pcbs_server" / "data" / "governorates.csv",
          encoding="utf-8-sig") as _f:
    GOVERNORATES_EN = {row["name_ar"]: row["name_en"] for row in csv.DictReader(_f)}

# Every text on the page, in both languages
LABELS = {
    "ar": {
        "types": NAMES_AR, "data_types": {"census": "تعداد", "projection": "إسقاط سكاني",
                                          "administrative": "بيانات إدارية"},
        "title": "تقرير التجمع: {name}", "page_title": "تقرير {name}",
        "subtitle": "محافظة {governorate} · تاريخ الإعداد {date} · PalGIS Assistant",
        "population": "عدد السكان {year} ({data_type})", "change": "التغير السكاني {a}–{b}",
        "mapped": "{type} المسجّلة", "per_1000": " · {rate} لكل 1000",
        "gap": "من المساحة أبعد من {distance} م عن مرفق صحي ({dunams:,} دونم)",
        "recommendations": "توصيات أولية للمراجعة", "no_recommendations": "لا توجد توصيات (بيانات غير كافية).",
        "facilities": "المرافق المسجّلة على الخريطة", "col_name": "الاسم", "col_type": "النوع",
        "col_distance": "المسافة عن مركز التجمع", "metres": "{d} م", "unnamed": "بدون اسم",
        "more": "… و{n} مرفقاً آخر (القائمة كاملة في جدول التطبيق).",
        "sources": "مصادر البيانات وحدودها",
        "osm": "المرافق: © OpenStreetMap contributors (رخصة ODbL)؛ بيانات OSM قد تكون غير مكتملة ونصفها بـ«المسجّلة».",
        "approximate": "حدود التجمع تقريبية (دائرة حول مركز التجمع) لعدم توفر مضلع في OpenStreetMap.",
        "boundary": "حدود التجمع: {source}.",
        "osm_down": "مصدر OpenStreetMap لم يكن متاحاً عند إعداد التقرير.",
        "distances": "المسافات خطّية (وليست مسافات طرق)، محسوبة بنظام UTM 36N في PostGIS. 1 دونم = 1000 م².",
        "limits": "أرقام السكان على مستوى التجمع بأكمله. التوصيات أولية لدعم القرار وليست قرارات تخطيطية.",
        "sample": "⚠️ تحتوي هذه الصفحة على بيانات تجريبية (SAMPLE) وليست أرقاماً رسمية من الجهاز المركزي للإحصاء "
                  "الفلسطيني.",
        "map_title": "المرافق المسجّلة وفجوة التغطية الصحية (بالأحمر)",
        "chart_title": "تطور عدد السكان 2017–2026", "chart_note": "إسقاطات منتصف العام (الجهاز المركزي للإحصاء الفلسطيني)",
        "year": "السنة", "people": "عدد السكان",
    },
    "en": {
        "types": NAMES_EN, "data_types": {"census": "census", "projection": "projection",
                                          "administrative": "administrative data"},
        "title": "Locality report: {name}", "page_title": "Report – {name}",
        "subtitle": "{governorate} Governorate · prepared {date} · PalGIS Assistant",
        "population": "Population {year} ({data_type})", "change": "Population change {a}–{b}",
        "mapped": "Mapped {type}", "per_1000": " · {rate} per 1,000",
        "gap": "of the area is more than {distance} m from a health facility ({dunams:,} dunams)",
        "recommendations": "Preliminary recommendations for review",
        "no_recommendations": "No recommendations (not enough data).",
        "facilities": "Mapped facilities", "col_name": "Name", "col_type": "Type",
        "col_distance": "Distance from the locality centre", "metres": "{d} m", "unnamed": "Unnamed",
        "more": "… and {n} more facilities (the full list is in the app's table).",
        "sources": "Data sources and limitations",
        "osm": "Facilities: © OpenStreetMap contributors (ODbL licence); OSM data may be incomplete, so we call them "
               "“mapped”.",
        "approximate": "The locality boundary is approximate (a circle around the locality centre) because "
                       "OpenStreetMap has no polygon for it.",
        "boundary": "Locality boundary: {source}.",
        "osm_down": "The OpenStreetMap source was not available when the report was made.",
        "distances": "Distances are straight lines (not road distances), measured in UTM 36N with PostGIS. "
                     "1 dunam = 1,000 m².",
        "limits": "Population figures are for the whole locality. Recommendations are preliminary decision "
                  "support, not planning decisions.",
        "sample": "⚠️ This page contains SAMPLE data, not official figures from the Palestinian Central Bureau "
                  "of Statistics.",
        "map_title": "Mapped facilities and health coverage gap (red)",
        "chart_title": "Population 2017–2026", "chart_note": "PCBS mid-year projections",
        "year": "Year", "people": "Population",
    },
}


def _text(lang: str):
    """A function that prepares text for matplotlib. Since matplotlib 3.11 the text engine joins Arabic
    letters and sets them right to left by itself, so the text is passed as it is. (Reshaping it
    ourselves, as older matplotlib needed, now reverses it a second time.)"""
    return str


def _png(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _polygons(geojson):
    """Each polygon of a GeoJSON geometry as a list of rings; ring 0 is the outline, the rest are holes.
    A ring is a list of [lon, lat] points."""
    if not geojson:
        return
    if geojson["type"] == "Polygon":
        yield geojson["coordinates"]
    elif geojson["type"] == "MultiPolygon":
        yield from geojson["coordinates"]
    elif geojson["type"] == "GeometryCollection":
        for g in geojson["geometries"]:
            yield from _polygons(g)


def _plot_geom(ax, geojson, **style):
    """Fill the polygons of a GeoJSON geometry; holes stay empty (e.g. served circles inside a gap)."""
    for rings in _polygons(geojson):
        points, codes = [], []
        for ring in rings:
            points += ring
            codes += [DrawPath.MOVETO] + [DrawPath.LINETO] * (len(ring) - 2) + [DrawPath.CLOSEPOLY]
        ax.add_patch(PathPatch(DrawPath(points, codes), **style))


def map_image(r: dict, lang: str = "ar") -> str:
    L, tx = LABELS[lang], _text(lang)
    fig, ax = plt.subplots(figsize=(5.2, 4.2))
    _plot_geom(ax, r.get("served_geojson"), color="#2e9e44", alpha=0.18, lw=0)
    _plot_geom(ax, r.get("gap_geojson"), color="#d62728", alpha=0.5, lw=0)
    for rings in _polygons(r["area_geojson"]):
        ax.plot([p[0] for p in rings[0]], [p[1] for p in rings[0]], color="#1f5fbf", lw=2)
    for t, feats in r["facilities"].items():
        if feats:
            ax.scatter([f["lon"] for f in feats], [f["lat"] for f in feats], s=14, color=COLORS[t],
                       label=tx(L["types"][t]), zorder=3, edgecolors="white", linewidths=0.4)
    ax.set_aspect(1 / 0.848)  # cos(32°): keeps the shape right at this latitude
    ax.set_xticks([]), ax.set_yticks([])
    if any(r["facilities"].values()):
        ax.legend(fontsize=7, loc="lower left")
    ax.set_title(tx(L["map_title"]), fontsize=9)
    ax.text(0.99, 0.01, "Data © OpenStreetMap contributors", transform=ax.transAxes, fontsize=6,
            ha="right", va="bottom", color="#444")
    return _png(fig)


def chart_image(r: dict, lang: str = "ar") -> str | None:
    series = r["population_series"]
    if not series:
        return None
    L, tx = LABELS[lang], _text(lang)
    fig, ax = plt.subplots(figsize=(4.6, 3.0))
    ax.plot([s["year"] for s in series], [s["population"] for s in series], marker="o", color="#2a6fb0")
    ax.set_title(tx(L["chart_title"]), fontsize=9)
    ax.set_xlabel(tx(L["year"]), fontsize=8), ax.set_ylabel(tx(L["people"]), fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(alpha=0.3)
    ax.text(0.01, 0.97, tx(L["chart_note"]), transform=ax.transAxes, fontsize=7, va="top")
    return _png(fig)


def render_html(r: dict, lang: str = "ar") -> str:
    """The whole report page as one HTML string."""
    L, e = LABELS[lang], html.escape
    name = (r.get("name_en") or r["name"]) if lang == "en" else r["name"]
    governorate = r["locality"].get("governorate", "")
    if lang == "en":
        governorate = GOVERNORATES_EN.get(governorate, governorate)
    latest, change, gap = r["population_latest"], r["population_change"], r["gap_summary"]
    sample = any("SAMPLE" in s["source_title"] for s in r["population_series"])

    tiles = []
    if latest:
        data_type = L["data_types"].get(latest["data_type"], latest["data_type"])
        tiles.append((f"{latest['population']:,}", L["population"].format(year=latest["year"], data_type=data_type)))
    if change:
        tiles.append((f"{change['percent']}%", L["change"].format(a=change["from_year"], b=change["to_year"])))
    for s in r["facility_summary"]:
        rate = L["per_1000"].format(rate=s["per_1000"]) if s["per_1000"] is not None else ""
        type_name = L["types"][s["type"]] if lang == "ar" else L["types"][s["type"]].lower()
        tiles.append((str(s["count"]), L["mapped"].format(type=type_name) + rate))
    if gap:
        tiles.append((f"{gap['gap_percent']}%", L["gap"].format(distance=gap["distance_m"], dunams=gap["gap_dunams"])))
    tiles_html = "".join(f"<div class='tile'><div class='v'>{e(v)}</div><div class='l'>{e(t)}</div></div>"
                         for v, t in tiles)

    def facility_name(f: dict) -> str:
        first, second = (f.get("name_en"), f.get("name")) if lang == "en" else (f.get("name"), f.get("name_en"))
        return first or second or L["unnamed"]

    rows = [(facility_name(f), L["types"][t],
             L["metres"].format(d=round(f["distance_m"])) if f.get("distance_m") is not None else "")
            for t, feats in r["facilities"].items() for f in feats]
    table = "".join(f"<tr><td>{e(a)}</td><td>{e(b)}</td><td>{e(c)}</td></tr>" for a, b, c in rows[:25])
    more = f"<p class='small'>{e(L['more'].format(n=len(rows) - 25))}</p>" if len(rows) > 25 else ""
    recs = "".join(f"<li>{e(x[lang])}</li>" for x in r["recommendations"]) or f"<li>{e(L['no_recommendations'])}</li>"
    chart = chart_image(r, lang)
    pcbs_sources = sorted({(s["source_title"], s["source_url"]) for s in r["population_series"]})
    src_items = "".join(f"<li>PCBS: {e(t)} – <a href='{e(u)}'>{e(u)}</a></li>" for t, u in pcbs_sources)
    banner = f"<div class='sample'>{e(L['sample'])}</div>" if sample else ""
    boundary = f"<li>{e(L['approximate'])}</li>" if r["boundary_approximate"] \
        else f"<li>{e(L['boundary'].format(source=r['boundary_source']))}</li>"
    osm_down = "" if r["osm_available"] else f"<li><b>{e(L['osm_down'])}</b></li>"
    direction = "rtl" if lang == "ar" else "ltr"
    align = "right" if lang == "ar" else "left"
    return f"""<!DOCTYPE html><html lang="{lang}" dir="{direction}"><head><meta charset="utf-8">
<title>{e(L['page_title'].format(name=name))}</title>
<style>
 @page {{ size: A4; margin: 12mm; }}
 body {{ font-family: 'Noto Naskh Arabic', 'Segoe UI', Tahoma, Arial, sans-serif; color:#222; margin:0; padding:14px;
        font-size:12.5px; }}
 h1 {{ font-size:20px; margin:0 0 2px; }} .sub {{ color:#555; margin-bottom:8px; }}
 .tiles {{ display:grid; grid-template-columns: repeat(4, 1fr); gap:6px; margin:8px 0; }}
 .tile {{ background:#f2f6fb; border:1px solid #d5e0ee; border-radius:6px; padding:6px; text-align:center; }}
 .tile .v {{ font-size:18px; font-weight:700; color:#1f4e8c; }} .tile .l {{ font-size:11px; color:#444; }}
 .grid {{ display:grid; grid-template-columns: 1.15fr 1fr; gap:10px; align-items:start; }}
 img {{ max-width:100%; }} table {{ width:100%; border-collapse:collapse; font-size:11px; }}
 td, th {{ border-bottom:1px solid #e3e3e3; padding:2px 4px; text-align:{align}; }}
 .box {{ background:#f7f7f7; border:1px solid #ddd; border-radius:6px; padding:6px 10px; font-size:11px; }}
 .sample {{ background:#fff3cd; border:1px solid #e0b100; padding:6px; border-radius:6px; font-weight:700; }}
 .small {{ font-size:10.5px; color:#555; }} h3 {{ margin:8px 0 4px; font-size:14px; }}
</style></head><body>
{banner}
<h1>{e(L['title'].format(name=name))}</h1>
<div class="sub">{e(L['subtitle'].format(governorate=governorate, date=date.today().isoformat()))}</div>
<div class="tiles">{tiles_html}</div>
<div class="grid">
  <div><img src="{map_image(r, lang)}" alt="map"></div>
  <div>{f'<img src="{chart}" alt="chart">' if chart else ''}
    <h3>{e(L['recommendations'])}</h3><ol>{recs}</ol></div>
</div>
<h3>{e(L['facilities'])}</h3>
<table><tr><th>{e(L['col_name'])}</th><th>{e(L['col_type'])}</th><th>{e(L['col_distance'])}</th></tr>{table}</table>{more}
<h3>{e(L['sources'])}</h3>
<div class="box"><ul>
 {src_items}
 <li>{e(L['osm'])}</li>
 {boundary}{osm_down}
 <li>{e(L['distances'])}</li>
 <li>{e(L['limits'])}</li>
</ul></div>
</body></html>"""
