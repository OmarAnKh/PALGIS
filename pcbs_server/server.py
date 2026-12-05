"""PCBS MCP server (custom, read-only).

Answers questions from cleaned PCBS tables (CSV files in pcbs_server/data/).
Every tool returns a JSON object:
  success -> {"status": "ok", "value": ..., "unit", "year", "data_type",
              "geography", "source_title", "source_url"}
  failure -> {"status": "not_available", "reason": "...", "suggestion": "..."}

Run it on its own (for MCP Inspector):   python -m pcbs_server.server
"""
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


LOCALITIES = _read("localities.csv")
POPULATION = _read("population.csv")
CENSUS = _read("census_2017.csv")
ENROLMENT = _read("enrolment.csv")
LAYERS = _read("layer_catalogue.csv")


def _not_available(reason_ar: str, reason_en: str, suggestion: str = "") -> dict:
    return {"status": "not_available", "reason": f"{reason_ar} / {reason_en}", "suggestion": suggestion}


def _ok(value, unit, year, data_type, geography, row) -> dict:
    return {"status": "ok", "value": value, "unit": unit, "year": str(year),
            "data_type": data_type, "geography": geography,
            "source_title": row["source_title"], "source_url": row["source_url"]}


def _locality_name(code: str) -> str:
    row = LOCALITIES[LOCALITIES.pcbs_code == code]
    return row.iloc[0]["name_ar"] if len(row) else code


# ---------------------------------------------------------------- tools
@mcp.tool()
def list_layers() -> dict:
    """List every data layer the system can use (the fixed layer catalogue).
    Call this when the user asks what data exist, or asks for a layer that may not exist
    (parcels, walking routes...). Each layer has its source, coverage, date, fields and query capability.
    Example: «ما البيانات المتوفرة؟»"""
    return {"status": "ok", "layers": LAYERS.to_dict(orient="records")}


@mcp.tool()
def find_locality(name: str) -> dict:
    """Find a Palestinian locality by Arabic or English name (any common spelling).
    Returns pcbs_code, name_ar, name_en, governorate, lat, lon for each match.
    If several match, ask the user which one. Example: «رام الله» or "Ram Allah"."""
    query = normalize(name)
    matches = []
    for _, row in LOCALITIES.iterrows():
        variants = [row["name_ar"], row["name_en"]] + row["alt_names"].split("|")
        variants = [normalize(v) for v in variants if v]
        best = max(fuzz.ratio(query, v) for v in variants)
        if query in variants:
            best = 100
        if best >= FUZZY_THRESHOLD:
            matches.append((best, row))
    if not matches:
        known = "، ".join(LOCALITIES.name_ar)
        return _not_available("هذا التجمع غير موجود في بيانات المشروع التجريبي",
                              "Locality not in the pilot data",
                              f"Available localities: {known}")
    matches.sort(key=lambda m: -m[0])
    cols = ["pcbs_code", "name_ar", "name_en", "governorate", "type", "lat", "lon"]
    return {"status": "ok", "matches": [{c: r[c] for c in cols} for _, r in matches],
            "count": len(matches)}


@mcp.tool()
def get_population(pcbs_code: str, year: int = 2021) -> dict:
    """Population of one locality for a year between 2017 and 2021 (PCBS publishes locality
    projections only up to 2021). data_type says census count or projection. Default: 2021.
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
    return result


@mcp.tool()
def population_change(pcbs_codes: list[str], from_year: int, to_year: int) -> dict:
    """Population change between two years for one or more localities:
    start, end, absolute change and % change for each.
    Example: «أيهما نما أكثر بين 2017 و2021: رام الله أم البيرة؟»"""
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
        return _not_available("لا تتوفر بيانات كافية", "Not enough data", "Check codes and years 2017-2021 (PCBS publishes locality figures only to 2021)")
    # the two years can come from different tables (e.g. an official row and a SAMPLE row): name every source
    used = POPULATION[POPULATION.pcbs_code.isin(pcbs_codes) & POPULATION.year.isin([str(from_year), str(to_year)])]
    return {"status": "ok", "value": results, "unit": "persons", "year": f"{from_year}-{to_year}",
            "data_type": "census|projection", "geography": "locality",
            "source_title": " | ".join(sorted(set(used.source_title))),
            "source_url": " | ".join(sorted(set(used.source_url)))}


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
        result["note"] = ("Governorate-level census figure (Ramallah & Al-Bireh governorate); PCBS does not "
                          "publish this table per locality.")
    return result


# English governorate names the model may send -> the Arabic name used in enrolment.csv
GOVERNORATE_EN = {name: "رام الله والبيرة" for name in (
    "ramallah & al-bireh", "ramallah and al-bireh", "ramallah & al bireh", "ramallah and al bireh",
    "ramallah", "ramallah & al-bireh governorate", "ramallah and al-bireh governorate")}


@mcp.tool()
def get_enrolment(governorate: str, school_year: str = "2024/2025") -> dict:
    """Number of basic-stage students in a GOVERNORATE (not a locality) for a school year,
    e.g. '2024/2025'. Always tell the user this is a governorate-level figure.
    Example: «كم طلبة المرحلة الأساسية في محافظة رام الله والبيرة 2024/2025؟»"""
    q = normalize(GOVERNORATE_EN.get(governorate.strip().lower(), governorate)).replace("محافظه ", "")
    school_year = school_year.replace("-", "/").replace(" ", "")   # "2024-2025" -> "2024/2025"
    for _, row in ENROLMENT.iterrows():
        g = normalize(row["governorate"])
        if (q in g or g in q or fuzz.partial_ratio(q, g) >= FUZZY_THRESHOLD) and row["school_year"] == school_year:
            result = _ok(int(row["basic_stage_students"]), "students", school_year,
                         "administrative", "governorate", row)
            result["governorate"] = row["governorate"]
            result["note"] = "Governorate-level figure, not available per locality"
            return result
    years = ", ".join(sorted(ENROLMENT.school_year.unique()))
    return _not_available("لا يوجد رقم التحاق لهذه المحافظة أو السنة",
                          "No enrolment figure for this governorate/year", f"Available years: {years}")


if __name__ == "__main__":
    mcp.run()  # stdio transport
