"""Tests for the PCBS server tools (they run on the SAMPLE rows)."""
from pcbs_server import server as s


def test_list_layers_has_ten_layers():
    out = s.list_layers()
    assert out["status"] == "ok"
    assert len(out["layers"]) == 10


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
    a = s.get_population("SAMPLE-RAM", 2017)
    b = s.get_population("SAMPLE-RAM", 2026)
    assert a["data_type"] == "census" and b["data_type"] == "projection"
    assert b["value"] > a["value"]
    assert "SAMPLE" in a["source_title"]


def test_population_missing_year():
    assert s.get_population("SAMPLE-RAM", 1990)["status"] == "not_available"


def test_population_change():
    out = s.population_change(["SAMPLE-RAM", "SAMPLE-BIR"], 2020, 2026)
    assert out["status"] == "ok"
    ram = out["value"][0]
    assert ram["absolute_change"] == ram["end"] - ram["start"]
    assert abs(ram["percent_change"] - 100 * ram["absolute_change"] / ram["start"]) < 0.01


def test_census_share_uses_numerator_and_denominator():
    out = s.get_census_indicator("SAMPLE-RAM", "age_5_14_share")
    assert out["status"] == "ok"
    assert out["value"] == round(100 * out["numerator"] / out["denominator"], 2)
    assert s.get_census_indicator("SAMPLE-RAM", "roads")["status"] == "not_available"


def test_enrolment_is_governorate_level():
    out = s.get_enrolment("محافظة رام الله والبيرة", "2024/2025")
    assert out["status"] == "ok"
    assert out["geography"] == "governorate"
    assert s.get_enrolment("رام الله والبيرة", "1999/2000")["status"] == "not_available"
