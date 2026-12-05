"""Tests for the AI-written answer report (backend/ai_report.py). Offline: the Groq call is replaced
by a fake, so no key and no internet are needed."""
import json

from backend import ai_report, answer_report

SQUARE = {"type": "Polygon", "coordinates": [[[35.19, 31.89], [35.22, 31.89], [35.22, 31.92],
                                              [35.19, 31.92], [35.19, 31.89]]]}


def make_snapshot(**changes) -> dict:
    """An answer about mapped health facilities in Ramallah, with one PCBS figure."""
    snap = {
        "question": "كم مرفقاً صحياً في رام الله؟", "answer": "يوجد **48** مرفقاً صحياً مسجّلاً على الخريطة.",
        "language": "ar", "created": "2026-12-05T10:00:00",
        "study_area": {"kind": "locality", "name": "رام الله", "name_en": "Ramallah", "geometry": SQUARE,
                       "point": [31.905, 35.205], "radius_m": None, "bbox": [31.89, 35.19, 31.92, 35.22],
                       "approximate": False, "source": "OpenStreetMap", "locality": {"governorate": "رام الله والبيرة"}},
        "view": {"layers": [{"kind": "area"}, {"kind": "facilities", "facility_type": "health",
                                               "features": [{"name": "عيادة", "lat": 31.9, "lon": 35.2}]}],
                 "table": {"kind": "facilities", "facility_type": "health",
                           "area": {"name_ar": "رام الله", "name_en": "Ramallah"},
                           "rows": [{"name": f"عيادة {i}", "name_en": "", "type": "health", "subtype": "clinic",
                                     "distance_m": 100 + i} for i in range(48)]},
                 "stats": [{"indicator": "get_population", "pcbs_code": "RAM", "locality": "رام الله",
                            "value": 42122, "unit": "persons", "year": "2021", "data_type": "projection",
                            "source": "SAMPLE — replace with official PCBS figures", "url": "https://pcbs.gov.ps"}]},
        "tool_log": [{"server": "osm", "tool": "search_category", "inputs": "{}", "result": "count 48"}],
        "locality_report": None,
    }
    snap.update(changes)
    return snap


GOOD_JSON = {"title": "Mapped health facilities in Ramallah",
             "summary": "There are 48 mapped health facilities. Ramallah has 42,122 residents (PCBS projection, 2021).",
             "key_findings": ["48 mapped health facilities were found.", "About 500 clinics are missing."],
             "map_reading": "Facilities are concentrated in the centre.",
             "recommendations": ["Verify on the ground that the 48 mapped facilities are complete."],
             "data_notes": ["The population figure is SAMPLE data, not official PCBS data."]}


def test_numbers_are_written_the_same_way():
    assert ai_report.numbers_in("47,021 و٢٠٢١ و12.50 و42 122 م") == {"47021", "2021", "12.5", "42122"}
    assert ai_report.numbers_in("no numbers here") == set()


def test_sentences_with_unknown_numbers_are_removed():
    allowed = {"48", "42122", "2021"}
    sections = {"summary": "There are 48 facilities. That is 3 times more than before. Population 42,122.",
                "key_findings": ["48 facilities.", "About 500 are missing."], "title": "Health in 2021"}
    clean, removed = ai_report.check_numbers(sections, allowed)
    assert clean["summary"] == "There are 48 facilities. Population 42,122."
    assert clean["key_findings"] == ["48 facilities."]
    assert clean["title"] == "Health in 2021" and removed == 2


def test_facts_are_compact_and_keep_sources():
    facts = ai_report.facts_for(make_snapshot())
    assert facts["results_table"]["total_rows"] == 48 and len(facts["results_table"]["rows"]) == ai_report.MAX_ROWS
    assert facts["pcbs_figures"][0]["sample"] is True                # SAMPLE data is flagged for the model
    assert facts["study_area"]["name_en"] == "Ramallah"
    assert "coordinates" not in json.dumps(facts)                    # no map geometry sent to the model
    assert any("red health facilities" in line for line in ai_report.legend_for(make_snapshot()))


def test_no_key_means_no_ai_text_but_a_report():
    snap = make_snapshot()
    ai = ai_report.write_report(snap, "en", api_key="", text_model="openai/gpt-oss-120b")
    assert ai == {"status": "unavailable", "reason": "no_key"}
    page = answer_report.render_html(snap, "en", ai=ai)
    assert "The AI-written text is not available (no Groq key is set)" in page
    assert "Answer report" in page and "48" in page                    # the data are still there


def test_vision_model_first_then_text_model(monkeypatch):
    calls = []

    def fake_groq(api_key, model, user_text, image_url):
        calls.append((model, image_url is not None, user_text))
        if len(calls) == 1:
            return "this is not JSON"                                   # the vision model fails
        return json.dumps(GOOD_JSON)

    monkeypatch.setattr(ai_report, "call_groq", fake_groq)
    ai = ai_report.write_report(make_snapshot(), "en", api_key="test-key", text_model="openai/gpt-oss-120b")
    assert [(m, img) for m, img, _ in calls] == [(ai_report.REPORT_MODEL, True), ("openai/gpt-oss-120b", False)]
    assert "MAP LEGEND" in calls[0][2] and "FACTS (JSON)" in calls[0][2] and "REPORT LANGUAGE: English" in calls[0][2]
    assert ai["status"] == "ok" and ai["model"] == "openai/gpt-oss-120b" and ai["used_image"] is False
    assert ai["key_findings"] == ["48 mapped health facilities were found."]   # "500" is not in the data
    assert ai["removed"] == 1


def test_report_page_with_ai_text(monkeypatch):
    monkeypatch.setattr(ai_report, "call_groq",
                        lambda *a: json.dumps({**GOOD_JSON, "map_reading": "<script>alert(1)</script> Centre."}))
    snap = make_snapshot()
    ai = ai_report.write_report(snap, "en", api_key="test-key", text_model="openai/gpt-oss-120b")
    page = answer_report.render_html(snap, "en", ai=ai)
    for text in ("Mapped health facilities in Ramallah", "Executive summary", "Key findings", "What the map shows",
                 "Preliminary recommendations for review", "answer (as shown in the chat)",
                 "written by the AI model qwen", "The population figure is SAMPLE data"):
        assert text in page, text
    assert "<script>" not in page and "&lt;script&gt;" in page          # model text is escaped
    arabic = answer_report.render_html(snap, "ar", ai=ai)
    assert "الملخص التنفيذي" in arabic and "ماذا تُظهر الخريطة" in arabic
