"""PCBS MCP server (custom, read-only).

Answers questions from cleaned PCBS tables (CSV files in pcbs_server/data/).
Every tool returns a JSON object:
  success -> {"status": "ok", "value": ..., "unit", "year", "data_type",
              "geography", "source_title", "source_url"}
  failure -> {"status": "not_available", "reason": "...", "suggestion": "..."}

Run it on its own (for MCP Inspector):   python -m pcbs_server.server
"""
import re
from pathlib import Path

import pandas as pd
from mcp.server.fastmcp import FastMCP
from rapidfuzz import fuzz

from common.text import normalize

DATA_DIR = Path(__file__).parent / "data"
FUZZY_THRESHOLD = 85

mcp = FastMCP("pcbs", log_level="WARNING")

# ---------------------------------------------------------------- load data once
def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / name, dtype=str, encoding="utf-8").fillna("")


LOCALITIES = _read("localities.csv")      # all of Palestine (scripts/prepare_localities.py)
POPULATION = _read("population.csv")
GOVERNORATES = _read("governorates.csv")  # the 16 governorates: Arabic + English name, region (WB / GZ)
CENSUS = _read("census_2017.csv")
ENROLMENT = _read("enrolment.csv")
LAYERS = _read("layer_catalogue.csv")
LATEST_YEAR = int(POPULATION.year.max())  # newest year PCBS publishes per locality (2026)
GAZA = set(GOVERNORATES[GOVERNORATES.region == "GZ"].name_ar)
GAZA_NOTE = ("PCBS projection published in 2021, before the war: the real population of Gaza localities is very "
             "different since October 2023 (displacement). Say so. / إسقاط نشره الجهاز عام 2021 قبل الحرب.")
MAX_MATCHES = 6


def _not_available(reason_ar: str, reason_en: str, suggestion: str = "") -> dict:
    return {"status": "not_available", "reason": f"{reason_ar} / {reason_en}", "suggestion": suggestion}


def _ok(value, unit, year, data_type, geography, row) -> dict:
    return {"status": "ok", "value": value, "unit": unit, "year": str(year),
            "data_type": data_type, "geography": geography,
            "source_title": row["source_title"], "source_url": row["source_url"]}


def _locality_name(code: str) -> str:
    row = LOCALITIES[LOCALITIES.pcbs_code == code]
    return row.iloc[0]["name_ar"] if len(row) else code


def _governorate_of(code: str) -> str:
    row = LOCALITIES[LOCALITIES.pcbs_code == code]
    return row.iloc[0]["governorate"] if len(row) else ""


def _governorate_en(name_ar: str) -> str:
    row = GOVERNORATES[GOVERNORATES.name_ar == name_ar]
    return row.iloc[0]["name_en"] if len(row) else ""


# ---------------------------------------------------------------- tools
@mcp.tool()
def list_layers() -> dict:
    """List every data layer the system can use (the fixed layer catalogue).
    Call this when the user asks what data exist, or asks for a layer that may not exist
    (parcels, walking routes...). Each layer has its source, coverage, date, fields and query capability.
    Example: «ما البيانات المتوفرة؟»"""
    return {"status": "ok", "layers": LAYERS.to_dict(orient="records")}


@mcp.tool()
def find_locality(name: str, governorate: str = "") -> dict:
    """Find a Palestinian locality (any of the ~460 PCBS localities in the West Bank and Gaza) by Arabic or
    English name, any common spelling. Returns pcbs_code, name_ar, name_en, governorate, lat, lon per match.
    Several villages can share a name: if several match, ask the user which one (name the governorates),
    then call again with governorate. Example: «رام الله» or "Ram Allah"; («الطيبة», governorate="جنين")."""
    # "name, governorate" in one text: «الطيبة، جنين», «الطيبة في جنين», "Tayba in Jenin"
    parts = re.split(r"\s*[،,]\s*|\s+في\s+(?:محافظة\s+)?|\s+in\s+", name.strip(), maxsplit=1)
    if not governorate and len(parts) == 2 and _match_governorate(parts[1]):
        name, governorate = parts
    query = normalize(name)
    rows = LOCALITIES
    if governorate.strip():
        gov = _match_governorate(governorate)
        if gov:
            rows = rows[rows.governorate == gov]
    exact, fuzzy = [], []
    for _, row in rows.iterrows():
        variants = [row["name_ar"], row["name_en"]] + row["alt_names"].split("|")
        variants = [normalize(v) for v in variants if v]
        if query in variants:
            exact.append((100, row))
            continue
        best = max(fuzz.ratio(query, v) for v in variants)
        if best >= FUZZY_THRESHOLD:
            fuzzy.append((best, row))
    # an exact name wins: «البيرة» must not also return look-alike names
    matches = exact or sorted(fuzzy, key=lambda m: -m[0])[:MAX_MATCHES]
    if not matches:
        return _not_available("هذا التجمع غير موجود في قائمة تجمعات الجهاز المركزي للإحصاء",
                              "Locality not in the PCBS locality list",
                              "Check the spelling, try the Arabic name, or name the governorate. "
                              "Some small localities have no map point yet (pcbs_server/data/localities_review.csv).")
    cols = ["pcbs_code", "name_ar", "name_en", "governorate", "type", "lat", "lon"]
    out = [{**{c: r[c] for c in cols}, "governorate_en": _governorate_en(r["governorate"])} for _, r in matches]
    result = {"status": "ok", "matches": out, "count": len(out)}
    if len({m["governorate"] for m in out}) > 1:
        result["note"] = "Localities in different governorates match: ask the user which one."
    return result


@mcp.tool()
def get_population(pcbs_code: str, year: int = LATEST_YEAR) -> dict:
    """Population of one locality for a year between 2017 and 2026 (PCBS mid-year projections per
    locality, published in 2021). Default: 2026, the latest year.
    Example: «كم عدد سكان رام الله عام 2021؟» -> get_population("<code>", 2021)"""
    rows = POPULATION[(POPULATION.pcbs_code == pcbs_code) & (POPULATION.year == str(year))]
    if rows.empty:
        years = sorted(POPULATION[POPULATION.pcbs_code == pcbs_code].year.unique())
        return _not_available("لا يوجد رقم سكان لهذا التجمع أو لهذه السنة",
                              "No population figure for this locality/year",
                              f"Available years: {', '.join(years) or 'none'}")
    row = rows.iloc[0]
    result = _ok(int(row["population"]), "persons", year, row["data_type"], "locality", row)
    result["locality"] = _locality_name(pcbs_code)
    if _governorate_of(pcbs_code) in GAZA:
        result["note"] = GAZA_NOTE
    return result


@mcp.tool()
def population_change(pcbs_codes: list[str], from_year: int, to_year: int) -> dict:
    """Population change between two years for one or more localities:
    start, end, absolute change and % change for each.
    Years 2017-2026. Example: «أيهما نما أكثر بين 2017 و2021: رام الله أم البيرة؟»"""
    results = []
    for code in pcbs_codes:
        a = get_population(code, from_year)
        b = get_population(code, to_year)
        if a["status"] != "ok" or b["status"] != "ok":
            results.append({"pcbs_code": code, "status": "not_available"})
            continue
        change = b["value"] - a["value"]
        place = LOCALITIES[LOCALITIES.pcbs_code == code].iloc[0]   # centre point, for the map
        results.append({"pcbs_code": code, "locality": a["locality"], "locality_en": place["name_en"],
                        "lat": float(place["lat"]), "lon": float(place["lon"]), "status": "ok",
                        "start": a["value"], "end": b["value"], "absolute_change": change,
                        "percent_change": round(100 * change / a["value"], 2),
                        "start_type": a["data_type"], "end_type": b["data_type"]})
    if not any(r["status"] == "ok" for r in results):
        return _not_available("لا تتوفر بيانات كافية", "Not enough data", f"Check codes and years 2017-{LATEST_YEAR}")
    # the two years can come from different tables (e.g. an official row and a SAMPLE row): name every source
    used = POPULATION[POPULATION.pcbs_code.isin(pcbs_codes) & POPULATION.year.isin([str(from_year), str(to_year)])]
    result = {"status": "ok", "value": results, "unit": "persons", "year": f"{from_year}-{to_year}",
              "data_type": "census|projection", "geography": "locality",
              "source_title": " | ".join(sorted(set(used.source_title))),
              "source_url": " | ".join(sorted(set(used.source_url)))}
    if any(_governorate_of(code) in GAZA for code in pcbs_codes):
        result["note"] = GAZA_NOTE
    return result


# Derived indicators: name -> (numerator indicators, denominator indicator, unit)
DERIVED = {
    "age_5_14_share": (["age_5_9", "age_10_14"], "pop_total", "% of population"),
    "apartments_share": (["housing_apartments"], "housing_occupied_total", "% of occupied housing units"),
}


@mcp.tool()
def get_census_indicator(pcbs_code: str, indicator: str) -> dict:
    """A 2017 census figure. PCBS publishes these tables for the whole GOVERNORATE, so for a locality
    code the governorate figure is returned (geography = "governorate"): always say so.
    indicator: 'age_5_14_share' (% aged 5-14), or a raw one: pop_total, age_5_9, age_10_14.
    Housing (apartments) is not available. Example: «ما نسبة السكان 5–14 سنة في رام الله؟»
    -> indicator='age_5_14_share'"""
    geography, data = "locality", CENSUS[CENSUS.pcbs_code == pcbs_code]
    if data.empty:   # no locality table: use the locality's governorate (census_2017.csv is keyed by its name)
        place = LOCALITIES[LOCALITIES.pcbs_code == pcbs_code]
        governorate = place.iloc[0]["governorate"] if not place.empty else pcbs_code
        geography, data = "governorate", CENSUS[CENSUS.pcbs_code == governorate]
    values = {r["indicator"]: r for _, r in data.iterrows()}
    if not values:
        return _not_available("جداول العمر لتعداد 2017 محمّلة لمحافظة رام الله والبيرة فقط حالياً",
                              "The 2017 census age tables are loaded only for Ramallah & Al-Bireh governorate",
                              "Population per locality (get_population) is available everywhere")
    if indicator in DERIVED:
        nums, den, unit = DERIVED[indicator]
        if den not in values or any(n not in values for n in nums):
            return _not_available("المؤشر غير متوفر (جداول المساكن لتعداد 2017 غير محمّلة)",
                                  "Indicator not available (2017 census housing tables are not loaded)",
                                  "Available: age_5_14_share, pop_total, age_5_9, age_10_14")
        numerator = sum(float(values[n]["value"]) for n in nums)
        denominator = float(values[den]["value"])
        result = _ok(round(100 * numerator / denominator, 2), unit, 2017, "census", geography, values[den])
        result.update({"numerator": numerator, "numerator_fields": nums,
                       "denominator": denominator, "denominator_field": den})
    elif indicator in values:
        row = values[indicator]
        result = _ok(float(row["value"]), row["unit"], 2017, "census", geography, row)
    else:
        return _not_available("المؤشر غير متوفر", "Indicator not available",
                              f"Use one of: {', '.join(['age_5_14_share'] + sorted(values))}")
    result["locality"] = _locality_name(pcbs_code)
    if geography == "governorate":
        result["governorate"] = data.iloc[0]["pcbs_code"]
        result["note"] = (f"Governorate-level census figure ({_governorate_en(result['governorate'])} governorate); "
                          "PCBS does not publish this table per locality.")
    return result


def _gov_key(text: str) -> str:
    """Governorate name for comparing: «محافظة رام الله والبيرة», "Ramallah and Al-Bireh Governorate"
    and "ramallah & al-bireh" all give the same key."""
    t = " " + normalize(text).replace("&", " and ").replace(" و", " and ") + " "
    for word in (" محافظه ", " governorate ", " the "):
        t = t.replace(word, " ")
    return " ".join(t.replace("al ", "al").split())


def _match_governorate(text: str) -> str | None:
    """Arabic governorate name for an Arabic or English name (short forms too: "Ramallah", «طوباس»)."""
    q = _gov_key(text)
    if not q:
        return None
    keys = [(g.name_ar, _gov_key(g.name_ar), _gov_key(g.name_en)) for g in GOVERNORATES.itertuples()]
    for name_ar, k_ar, k_en in keys:
        if q in (k_ar, k_en):
            return name_ar
    for name_ar, k_ar, k_en in keys:   # first part: "Ramallah" -> Ramallah & Al-Bireh, «طوباس» -> Tubas ...
        if q in (k_ar.split(" and ")[0], k_en.split(" and ")[0]):
            return name_ar
    score, name_ar = max((max(fuzz.ratio(q, k_ar), fuzz.ratio(q, k_en)), name_ar) for name_ar, k_ar, k_en in keys)
    return name_ar if score >= FUZZY_THRESHOLD else None


@mcp.tool()
def get_enrolment(governorate: str, school_year: str = "2024/2025") -> dict:
    """Number of basic-stage students in a GOVERNORATE (not a locality) for a school year,
    e.g. '2024/2025'. Always tell the user this is a governorate-level figure.
    Example: «كم طلبة المرحلة الأساسية في محافظة رام الله والبيرة 2024/2025؟»"""
    gov = _match_governorate(governorate)
    school_year = school_year.replace("-", "/").replace(" ", "")   # "2024-2025" -> "2024/2025"
    for _, row in ENROLMENT.iterrows():
        if row["governorate"] == gov and row["school_year"] == school_year:
            result = _ok(int(row["basic_stage_students"]), "students", school_year,
                         "administrative", "governorate", row)
            result["governorate"] = row["governorate"]
            result["note"] = "Governorate-level figure, not available per locality"
            return result
    if gov is None:
        return _not_available("لم أتعرّف على اسم المحافظة", "Unknown governorate",
                              "Governorates: " + "، ".join(GOVERNORATES.name_ar))
    years = ", ".join(sorted(ENROLMENT[ENROLMENT.governorate == gov].school_year.unique()))
    return _not_available("لا يوجد رقم التحاق لهذه المحافظة أو السنة",
                          "No enrolment figure for this governorate/year", f"Available years: {years}")


if __name__ == "__main__":
    mcp.run()  # stdio transport
