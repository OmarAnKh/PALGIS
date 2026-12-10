"""Tests for the PCBS server tools (official PCBS tables for all of Palestine)."""
import pandas as pd

from pcbs_server import server as s


def test_list_layers_has_eighteen_layers():
    out = s.list_layers()
    assert out["status"] == "ok"
    assert len(out["layers"]) == 18          # 11 own/OSM/PCBS layers + 7 official GeoMOLG layers
    assert all(layer["fields"] and layer["query_capability"] for layer in out["layers"])
    assert sum(layer["server"] == "ArcGIS (GeoMOLG)" for layer in out["layers"]) == 7


def test_find_locality_spellings():
    for name in ["رام الله", "رامالله", "Ram Allah", "ramallah", "رامَ الله"]:
        out = s.find_locality(name)
        assert out["status"] == "ok", name
        assert out["matches"][0]["name_en"] == "Ramallah"
    out = s.find_locality("البيره")
    assert out["count"] == 1 and out["matches"][0]["name_en"] == "Al-Bireh"   # exact name: no look-alikes


def test_find_locality_all_of_palestine():
    for name, gov in [("بيت لحم", "بيت لحم"), ("Jenin", "جنين"), ("نابلس", "نابلس"), ("دير البلح", "دير البلح")]:
        out = s.find_locality(name)
        assert out["status"] == "ok", name
        assert out["matches"][0]["governorate"] == gov and out["matches"][0]["governorate_en"]


def test_find_locality_same_name_in_two_governorates():
    out = s.find_locality("الطيبة")
    govs = {m["governorate"] for m in out["matches"]}
    assert len(govs) > 1 and "note" in out          # the model must ask which one
    only = s.find_locality("الطيبة", governorate="Jenin")
    assert {m["governorate"] for m in only["matches"]} == {"جنين"}


def test_find_locality_unknown():
    assert s.find_locality("مدينة غير موجودة إطلاقاً")["status"] == "not_available"


def test_locality_data_is_complete():
    loc = s.LOCALITIES
    assert set(loc.governorate) <= set(s.GOVERNORATES.name_ar) and len(s.GOVERNORATES) == 16
    assert loc.pcbs_code.is_unique and len(loc) > 400
    assert (loc.name_ar != "").all() and (loc.name_en != "").all()
    lat, lon = pd.to_numeric(loc.lat), pd.to_numeric(loc.lon)
    assert lat.between(31.2, 32.6).all() and lon.between(34.2, 35.6).all()
    years = s.POPULATION.groupby("pcbs_code").year.nunique()
    assert all(years.get(code) == 10 for code in loc.pcbs_code)   # 2017 ... 2026 for every locality


def test_population_projection_years():
    a = s.get_population("301810", 2017)
    b = s.get_population("301810", 2021)
    assert a["data_type"] == "projection" and a["value"] == 38660 and b["value"] == 42122
    latest = s.get_population("301810")                          # default = latest year
    assert latest["year"] == "2026" and latest["value"] == 46528
    assert "2017-2026" in latest["source_title"] and "note" not in latest


def test_gaza_population_has_note():
    code = s.LOCALITIES[s.LOCALITIES.governorate == "دير البلح"].iloc[0]["pcbs_code"]
    assert "2021" in s.get_population(code)["note"]


def test_population_missing_year():
    assert s.get_population("301810", 1990)["status"] == "not_available"


def test_population_change():
    out = s.population_change(["301810", "301790"], 2017, 2021)
    assert out["status"] == "ok"
    ram = out["value"][0]
    assert ram["absolute_change"] == ram["end"] - ram["start"]
    assert abs(ram["percent_change"] - 100 * ram["absolute_change"] / ram["start"]) < 0.01
    assert ram["lat"] and ram["lon"] and ram["locality_en"] == "Ramallah"   # for the map
    assert "SAMPLE" not in out["source_title"] and "2017-2026" in out["source_title"]


def test_census_share_uses_numerator_and_denominator():
    out = s.get_census_indicator("301810", "age_5_14_share")
    assert out["status"] == "ok"
    assert out["value"] == round(100 * out["numerator"] / out["denominator"], 2)
    # PCBS publishes the age table for the governorate only: (37,484 + 34,719) / 322,193
    assert out["geography"] == "governorate" and out["value"] == 22.41 and "Ramallah" in out["note"]
    assert s.get_census_indicator("301810", "roads")["status"] == "not_available"
    assert s.get_census_indicator("301790", "apartments_share")["status"] == "not_available"  # no housing table
    jenin = s.LOCALITIES[s.LOCALITIES.governorate == "جنين"].iloc[0]["pcbs_code"]
    assert s.get_census_indicator(jenin, "age_5_14_share")["status"] == "not_available"   # not loaded yet


def test_enrolment_is_governorate_level():
    out = s.get_enrolment("محافظة رام الله والبيرة", "2024/2025")
    assert out["status"] == "ok"
    assert out["geography"] == "governorate"
    assert out["value"] == 78357                                   # PCBS table, all supervising authorities
    assert s.get_enrolment("Ramallah & Al-Bireh", "2024-2025")["value"] == 78357   # English name, "-" year
    assert s.get_enrolment("Ramallah", "2024/2025")["value"] == 78357
    assert s.get_enrolment("رام الله والبيرة", "1999/2000")["status"] == "not_available"


def test_enrolment_other_governorates():
    assert s.get_enrolment("الخليل", "2024/2025")["value"] == 198199
    assert s.get_enrolment("غزة", "2022/2023")["governorate"] == "غزة"            # not «شمال غزة»
    assert s.get_enrolment("North Gaza", "2022/2023")["governorate"] == "شمال غزة"
    assert s.get_enrolment("Gaza", "2024/2025")["status"] == "not_available"     # PCBS: ".." after 2023


def test_find_locality_with_governorate_in_the_name():
    for text in ["الطيبة، جنين", "الطيبة في جنين", "At Tayba in Jenin"]:
        out = s.find_locality(text)
        assert {m["governorate"] for m in out["matches"]} == {"جنين"}, text
    assert s.find_locality("بيت لحم")["matches"][0]["name_en"].startswith("Bethlehem")   # not split
