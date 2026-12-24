"""Which cities teach the rules, and how stored baskets are used (geo/city_rules.py)."""
from geo import city_rules


def test_baskets_keep_every_business_and_only_selected_categories():
    stored = {"cities": [], "baskets": [{"id": "1", "own": ["cafes"], "near": {"banks": 100}},
                                        {"id": "2", "own": ["banks"], "near": {"cafes": 600}}]}
    assert city_rules.baskets_for(stored, ["cafes"], 500) == [{"cafes": 1.0}, {}]   # same number of baskets
    assert city_rules.baskets_for(stored, ["cafes", "banks"], 1000)[1] == {"banks": 1.0, "cafes": 50 / 600}
    assert city_rules.source_info(stored)["basket_count"] == 2


def test_rules_must_beat_every_shuffle():
    stored = {"chance": {"500": {"a=>b": [1.2, 1.5], "c=>b": [1.0, 2.0]}}}
    rules = [{"antecedent": ["a"], "consequent": "b", "lift": 1.8}, {"antecedent": ["c"], "consequent": "b", "lift": 1.8},
             {"antecedent": ["d"], "consequent": "b", "lift": 9}]          # d=>b: never seen in the shuffle table
    kept = city_rules.beats_chance(stored, rules, 500)
    assert [r["antecedent"] for r in kept] == [["a"]] and kept[0]["times_chance"] == 1.5
    assert city_rules.beats_chance(stored, rules, 1000) == []


def test_training_cities_are_big_west_bank_cities_with_outlines(postgis):
    cities = city_rules.training_cities()
    names = {c["name_en"] for c in cities}
    assert {"Ramallah", "Nablus", "Hebron (Al Khalil)"} <= names
    assert not names & {"Gaza", "Khan Yunis", "Yatta"}              # Gaza and circle-only cities are left out
    assert all(c["population"] >= city_rules.MIN_POPULATION for c in cities)
