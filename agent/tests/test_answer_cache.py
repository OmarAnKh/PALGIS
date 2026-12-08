"""Saved answers (agent/answer_cache.py) and saved steps (agent/step_cache.py).
Offline: the meaning call to Groq is replaced by a fixed dict, the answering model by a scripted fake.
The rows these tests save are deleted again, so the app's own saved answers are not touched."""
import pytest
from langchain_core.messages import AIMessage

import agent.agent as A
from agent import answer_cache, step_cache
from agent.mcp_hub import MCPHub
from agent.session import Session
from agent.tests.test_agent_offline import FakeLLM
from geo import db


def meaning(**kw) -> dict:
    base = {"task": "population", "places": ["رام الله"], "facility_types": [], "numbers": {"year": 2021},
            "topic": "", "uses_map": False, "route_to": ""}
    return {**base, **kw}


# ------------------------------------------------------------------ the key
def test_same_meaning_same_key_whatever_the_spelling():
    S = Session()
    assert answer_cache.key_for(meaning(places=["رام الله"]), S) == answer_cache.key_for(meaning(places=["Ramallah"]), S)
    assert answer_cache.key_for(meaning(places=["رام الله", "البيرة"]), S) == \
        answer_cache.key_for(meaning(places=["البيرة", "رام الله"]), S)


def test_different_numbers_places_or_language_give_different_keys():
    S, en = Session(), Session(language="en")
    key = answer_cache.key_for(meaning(), S)
    assert key != answer_cache.key_for(meaning(numbers={"year": 2026}), S)
    assert key != answer_cache.key_for(meaning(places=["البيرة"]), S)
    assert key != answer_cache.key_for(meaning(), en)
    gap = meaning(task="coverage_gap", facility_types=["health"])
    assert answer_cache.key_for({**gap, "numbers": {"distance_m": 500}}, S) != \
        answer_cache.key_for({**gap, "numbers": {"distance_m": 800}}, S)


def test_chit_chat_is_never_saved():
    assert answer_cache.key_for(meaning(task="other"), Session()) is None


def test_map_questions_depend_on_the_map_selection():
    a, b = Session(), Session()
    a.study_area = {"kind": "point", "point": (31.9, 35.2), "radius_m": 500}
    b.study_area = {"kind": "point", "point": (31.95, 35.21), "radius_m": 500}
    here = meaning(task="facilities", places=[], facility_types=["schools"], uses_map=True)
    assert answer_cache.key_for(here, a) != answer_cache.key_for(here, b)
    # a named locality does not depend on the map when nothing else is selected, or the place itself ...
    named = meaning(task="facilities", facility_types=["schools"])
    ram = Session()
    ram.study_area = {"kind": "locality", "locality": {"pcbs_code": "301810"}}
    assert answer_cache.key_for(named, Session()) == answer_cache.key_for(named, ram)
    # ... but with ANOTHER area selected the model may answer for that area: a different key
    assert answer_cache.key_for(named, a) != answer_cache.key_for(named, Session())
    assert answer_cache.key_for(named, a) != answer_cache.key_for(named, b)
    # ... but "nearest" and routes always do (they start from the clicked point / route points)
    nearest = meaning(task="nearest", facility_types=["health"])
    assert answer_cache.key_for(nearest, a) != answer_cache.key_for(nearest, b)


def test_gap_without_a_distance_depends_on_the_last_distance():
    a, b = Session(), Session()
    b.last_distance = {"health": 800}
    gap = meaning(task="coverage_gap", facility_types=["health"], numbers={})
    assert answer_cache.key_for(gap, a) != answer_cache.key_for(gap, b)


def test_errors_questions_back_and_failed_steps_are_not_saved():
    ok = {"answer": "عدد السكان 38,998 نسمة.", "model": "m", "notice": "", "tool_log": [{"result": "{}"}]}
    assert answer_cache.worth_saving(ok, [])
    assert not answer_cache.worth_saving({**ok, "answer": "أي بيت عور تقصد؟"}, [])
    assert not answer_cache.worth_saving({**ok, "answer": "⚠️ حدث خطأ"}, [])
    assert answer_cache.worth_saving({**ok, "notice": "⏳ fallback model"}, [])   # numbers come from tools
    for status in ("source_unavailable: osm", "need_study_area: x", "no_route: y", "network_preparing: z"):
        assert not answer_cache.worth_saving({**ok, "tool_log": [{"result": status}]}, [])


# ------------------------------------------------------------------ the whole agent
@pytest.fixture(scope="module")
def hub():
    return MCPHub(disabled={"osm"})


@pytest.fixture
def saved_results(postgis, monkeypatch):
    """Saved results switched on, the meaning call faked; the rows saved by the test are deleted after."""
    monkeypatch.setenv("SAVED_RESULTS", "1")
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(answer_cache, "meaning_of", lambda q, h, a, k: meaning(test_marker="answer-cache-test"))
    yield
    db.query("DELETE FROM answer_cache WHERE meaning->>'test_marker' = 'answer-cache-test'")


def scripted(monkeypatch, calls: list):
    def make(**kw):
        calls.append(kw["model"])
        return FakeLLM(messages=iter([
            AIMessage("", tool_calls=[{"name": "get_population", "id": "1",
                                       "args": {"pcbs_code": "301810", "year": 2021}}]),
            AIMessage("عدد سكان رام الله 38,998 نسمة.")]))
    monkeypatch.setattr(A, "ChatGroq", make)


def test_same_meaning_is_answered_from_the_saved_result(saved_results, hub, monkeypatch):
    calls = []
    scripted(monkeypatch, calls)
    agent = A.PalGISAgent(hub)
    db.query("DELETE FROM answer_cache WHERE meaning->>'test_marker' = 'answer-cache-test'")
    first = agent.ask(Session(), "كم عدد سكان رام الله عام 2021؟")
    assert "cached" not in first and len(calls) == 1

    S = Session()
    second = agent.ask(S, "ما عدد السكان في مدينة رام الله سنة 2021")   # same meaning, other words
    assert len(calls) == 1                                               # the big model was not called again
    assert second["answer"] == first["answer"] and second["cached"]["hits"] == 1
    assert second["tool_log"][0]["tool"] == "answer_cache (hit)" and second["tool_log"][0]["why_ar"]
    assert any(e["tool"] == "get_population" for e in second["tool_log"])   # the original steps are shown
    assert S.history[-1][1] == first["answer"]

    third = agent.ask(Session(), "كم عدد سكان رام الله عام 2021؟", refresh=True)   # «إعادة الحساب»
    assert "cached" not in third and len(calls) == 2


def test_old_or_other_version_results_are_not_used(saved_results, hub, monkeypatch):
    scripted(monkeypatch, [])
    agent = A.PalGISAgent(hub)
    agent.ask(Session(), "كم عدد سكان رام الله عام 2021؟")
    key = answer_cache.key_for(meaning(), Session())
    row = db.one("SELECT data_version FROM answer_cache WHERE key = %(k)s", {"k": key})
    assert row and answer_cache.lookup(key, row["data_version"])
    assert answer_cache.lookup(key, "another-data-version") is None
    db.query("UPDATE answer_cache SET created_at = now() - interval '8 days' WHERE key = %(k)s", {"k": key})
    assert answer_cache.lookup(key, row["data_version"]) is None


# ------------------------------------------------------------------ saved steps
def test_a_heavy_step_is_worked_out_once(postgis, monkeypatch):
    monkeypatch.setenv("SAVED_RESULTS", "1")
    runs = []

    def slow_sum(a, b):
        runs.append(1)
        return {"total": a + b}

    key = step_cache.key_of(slow_sum, (2, 3), [])
    db.query("DELETE FROM step_cache WHERE key = %(k)s", {"k": key})
    try:
        assert step_cache.run(slow_sum, 2, 3) == ({"total": 5}, None)
        result, saved = step_cache.run(slow_sum, 2, 3)
        assert result == {"total": 5} and saved["hits"] == 1 and len(runs) == 1
        assert step_cache.step_name("coverage_gap", saved) == "saved step: coverage_gap"
        assert step_cache.run(slow_sum, 2, 4)[1] is None and len(runs) == 2       # other inputs: worked out
    finally:
        db.query("DELETE FROM step_cache WHERE step = 'slow_sum'")


def test_saved_steps_off_in_tests_by_default(postgis):
    runs = []
    step_cache.run(lambda: runs.append(1))
    step_cache.run(lambda: runs.append(1))
    assert len(runs) == 2


def test_rules_questions_are_keyed_by_their_text():
    S, doc = Session(), meaning(task="documents", places=[], numbers={})
    zone_a = answer_cache.key_for(doc, S, "ما هي الارتدادات المطلوبة للبناء في منطقة سكن (أ)؟")
    zone_b = answer_cache.key_for(doc, S, "ما هي الارتدادات المطلوبة للبناء في منطقة سكن (ب)؟")
    assert zone_a != zone_b
    assert zone_a == answer_cache.key_for(doc, S, "ما هي الارتدادات المطلوبة للبناء في منطقة سكن (أ)")


def test_a_hit_keeps_the_other_users_own_selection(saved_results, hub, monkeypatch):
    scripted(monkeypatch, [])
    agent = A.PalGISAgent(hub)
    first_user = Session()
    first_user.view = {"layers": [{"kind": "area"}]}          # an earlier map of the first user
    first_user.last_distance = {"schools": 500}
    agent.ask(first_user, "كم عدد سكان رام الله عام 2021؟", refresh=True)

    other = Session()
    other.last_distance = {"health": 800}
    res = agent.ask(other, "ما عدد السكان في مدينة رام الله سنة 2021")
    assert res["cached"]
    assert other.study_area is None and other.last_distance == {"health": 800}
    assert "layers" not in res["view"]                         # not the first user's earlier map


def test_words_like_city_do_not_change_the_place():
    S = Session()
    key = answer_cache.key_for(meaning(places=["رام الله"]), S)
    assert answer_cache.key_for(meaning(places=["مدينة رام الله"]), S) == key
    assert answer_cache.key_for(meaning(places=["Ramallah city"]), S) == key


def test_a_hit_moves_the_other_user_to_the_place_the_map_shows(saved_results, hub, monkeypatch):
    """User A already had Ramallah selected (so the answer did not change the study area) and got a gap map.
    User B, with nothing selected, gets the saved answer: B's study area must become Ramallah too, or B's
    report and follow-up questions («غيّر المسافة») would not use the area of Ramallah's map."""
    from agent import osm_data
    from agent.tests.test_agent_offline import fake_facilities
    monkeypatch.setattr(osm_data, "get_facilities", fake_facilities)
    monkeypatch.setattr(answer_cache, "meaning_of", lambda q, h, a, k: meaning(
        task="coverage_gap", facility_types=["health"], numbers={"distance_m": 1000},
        test_marker="answer-cache-test"))
    hub.status["osm"] = "ok"
    try:
        monkeypatch.setattr(A, "ChatGroq", lambda **kw: FakeLLM(messages=iter([
            AIMessage("", tool_calls=[{"name": "coverage_gap", "id": "1",
                                       "args": {"facility_type": "health", "distance_m": 1000}}]),
            AIMessage("الفجوة في رام الله محسوبة.")])))
        agent = A.PalGISAgent(hub)
        first = Session()
        from pcbs_server.server import find_locality
        from geo import helpers
        ram = find_locality("رام الله")["matches"][0]
        first.set_locality(ram, helpers.get_locality_boundary(ram))   # chosen on the map before asking
        agent.ask(first, "حدد المناطق في رام الله التي تبعد أكثر من كيلومتر عن أقرب مركز صحي", refresh=True)

        other = Session()
        res = agent.ask(other, "ما المناطق في رام الله البعيدة أكثر من 1 كم عن المراكز الصحية؟")
        assert res["cached"]
        assert other.study_area["kind"] == "locality" and other.study_area["locality"]["pcbs_code"] == "301810"
    finally:
        hub.status["osm"] = "disabled"


def test_a_question_naming_a_place_with_another_area_selected(saved_results, hub, monkeypatch):
    """The user's case: «أفضل أماكن لصيدلية في نابلس» asked with all of Nablus selected, then with a small drawn
    part of Nablus (the model answers for the drawn part), then with all of Nablus again: the third answer must
    be the Nablus one, never the drawn part's."""
    from geo import helpers
    from pcbs_server.server import find_locality
    monkeypatch.setattr(answer_cache, "meaning_of", lambda q, h, a, k: meaning(
        task="coverage_gap", places=["نابلس"], facility_types=["pharmacies"], numbers={},
        test_marker="answer-cache-test"))
    answers = iter(["جواب نابلس كلها", "جواب الجزء الصغير"])
    monkeypatch.setattr(A, "ChatGroq", lambda **kw: FakeLLM(messages=iter([AIMessage(next(answers))])))
    agent, S = A.PalGISAgent(hub), Session()
    nablus = find_locality("نابلس")["matches"][0]
    S.set_locality(nablus, helpers.get_locality_boundary(nablus))
    q = "حدد لي أفضل أماكن لبناء صيدلية في نابلس"
    assert agent.ask(S, q)["answer"] == "جواب نابلس كلها"

    S.set_polygon(helpers.box(35.25, 32.21, 35.26, 32.22))          # a small part of Nablus
    small = agent.ask(S, q)
    assert "cached" not in small and small["answer"] == "جواب الجزء الصغير"

    S.set_locality(nablus, helpers.get_locality_boundary(nablus))  # all of Nablus again
    again = agent.ask(S, q)
    assert again["answer"] == "جواب نابلس كلها" and again["cached"]


def test_what_is_asked_is_part_of_the_key():
    """«حدد لي صيدليات نابلس» (list), «كم صيدلية في نابلس» (count) and «أفضل مكان لصيدلية في نابلس»
    (where to build) are three different answers."""
    S, base = Session(), meaning(task="facilities", places=["نابلس"], facility_types=["pharmacies"], numbers={})
    listed = answer_cache.key_for({**base, "asks": "list"}, S)
    counted = answer_cache.key_for({**base, "asks": "count"}, S)
    where = answer_cache.key_for({**base, "task": "site_selection", "asks": "where_to_build"}, S)
    assert len({listed, counted, where}) == 3
