"""Tests for the PCBS server tools (they run on the SAMPLE rows)."""
from pcbs_server import server as s


def test_list_layers_has_twelve_layers():
    out = s.list_layers()
    assert out["status"] == "ok"
    assert len(out["layers"]) == 12
    assert all(layer["fields"] and layer["query_capability"] for layer in out["layers"])


def test_find_locality_spellings():
    for name in ["رام الله", "رامالله", "Ram Allah", "ramallah", "رامَ الله"]:
        out = s.find_locality(name)
        assert out["status"] == "ok", name
        assert out["matches"][0]["name_en"] == "Ramallah"
    assert s.find_locality("البيره")["matches"][0]["name_en"] == "Al-Bireh"


def test_find_locality_unknown():
    out = s.find_locality("بيت لحم")
    assert out["status"] == "not_available"


def test_population_census_and_projection():
    a = s.get_population("301810", 2017)
    b = s.get_population("301810", 2021)
    assert a["data_type"] == "projection" and b["data_type"] == "projection"
    assert b["value"] > a["value"]
    assert a["value"] == 38660 and "SAMPLE" not in a["source_title"]  # official PCBS row
    assert "SAMPLE" not in b["source_title"] and b["value"] == 42122
    assert s.get_population("301810", 2026)["status"] == "not_available"  # PCBS stops at 2021


def test_population_missing_year():
    assert s.get_population("301810", 1990)["status"] == "not_available"


def test_population_change():
    out = s.population_change(["301810", "301790"], 2017, 2021)
    assert out["status"] == "ok"
    ram = out["value"][0]
    assert ram["absolute_change"] == ram["end"] - ram["start"]
    assert abs(ram["percent_change"] - 100 * ram["absolute_change"] / ram["start"]) < 0.01
    assert ram["lat"] and ram["lon"] and ram["locality_en"] == "Ramallah"   # for the map
    assert "SAMPLE" not in out["source_title"] and "2017-2021" in out["source_title"]


def test_census_share_uses_numerator_and_denominator():
    out = s.get_census_indicator("301810", "age_5_14_share")
    assert out["status"] == "ok"
    assert out["value"] == round(100 * out["numerator"] / out["denominator"], 2)
    # PCBS publishes the age table for the governorate only: (37,484 + 34,719) / 322,193
    assert out["geography"] == "governorate" and out["value"] == 22.41 and "note" in out
    assert s.get_census_indicator("301810", "roads")["status"] == "not_available"
    assert s.get_census_indicator("301790", "apartments_share")["status"] == "not_available"  # no housing table


def test_enrolment_is_governorate_level():
    out = s.get_enrolment("محافظة رام الله والبيرة", "2024/2025")
    assert out["status"] == "ok"
    assert out["geography"] == "governorate"
    assert out["value"] == 78357                                   # PCBS table, all supervising authorities
    assert s.get_enrolment("Ramallah & Al-Bireh", "2024-2025")["value"] == 78357   # English name, "-" year
    assert s.get_enrolment("رام الله والبيرة", "1999/2000")["status"] == "not_available"
