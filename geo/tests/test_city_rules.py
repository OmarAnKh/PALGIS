"""Which cities teach the rules, and how stored baskets are used (geo/city_rules.py)."""
from geo import city_rules


def test_baskets_keep_empty_cells_and_only_selected_categories():
    stored = {"cities": [], "baskets": [["cafes", "banks"], ["banks"], []]}
    assert city_rules.baskets_for(stored, ["cafes"]) == [["cafes"], [], []]
    assert city_rules.source_info(stored)["empty_cell_count"] == 1


def test_training_cities_are_big_west_bank_cities_with_outlines(postgis):
    cities = city_rules.training_cities()
    names = {c["name_en"] for c in cities}
    assert {"Ramallah", "Nablus", "Hebron (Al Khalil)"} <= names
    assert not names & {"Gaza", "Khan Yunis", "Yatta"}              # Gaza and circle-only cities are left out
    assert all(c["population"] >= city_rules.MIN_POPULATION for c in cities)
