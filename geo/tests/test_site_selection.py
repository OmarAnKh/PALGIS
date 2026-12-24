"""Site finder scoring (geo/site_selection.py) on hand-made points: no database needed."""
import pytest

from geo import site_selection as ss


def rule(confidence=0.8, count=10, antecedent=("schools",), times=1.2):
    return {"antecedent": list(antecedent), "consequent": "cafes", "confidence": confidence, "count": count,
            "lift": 1.5, "times_chance": times}


def cell(point_id, values, times=1.2, weight=0.5, neutral=(), x=None, y=0.0, strength=0.4):
    """A scored point; x defaults to 1 km per id number so points are far apart."""
    return {"id": point_id, "lat": 31.9, "lon": 35.2, "x": x if x is not None else 1000.0 * int(point_id.split(":")[0]),
            "y": y, "rule": rule(times=times), "antecedent_weight": weight, "strength": strength,
            "rule_count": 1, "values": values, "neutral": list(neutral),
            "raw": {"lat": 31.9, "lon": 35.2, "street": None, "street_en": None, "competitor_m": 500,
                    "road_m": 100, "building_share": 0.2, "main_zone": None, "zone_class": None}}


def full(v):
    return {name: v for name in ss.CRITERIA}


@pytest.mark.parametrize("name, value, key", [
    ("تجاري طولي", 1.0, "commercial"), ("مركز تجاري رئيسي باحكام خاصة 4", 1.0, "commercial"),
    ("منطقة البلدة القديمة", 1.0, "commercial"), ("سكن أ", 0.5, "dense_housing"),
    ("سكن ب باحكام خاصة", 0.5, "dense_housing"), ("سكن ج", 0.25, "low_housing"),
    ("سكن زراعي", 0.25, "low_housing"), ("منطقة صناعية", 0.25, "low_housing"),
    ("شارع مصدق", None, "street"), ("طريق مشاه", None, "street"), ("مقابر", 0.0, "other"), ("حديقة عامة", 0.0, "other"),
    ("مباني عامة", 0.0, "other"), (None, 0.0, "other")])
def test_zone_classes(name, value, key):
    assert ss.zone_class(name) == (value, key)


def test_eligible_points_take_the_strongest_rule():
    analysis = {"rules": [rule(0.6, 20), rule(0.9, 6), rule(0.9, 8)],
                "candidates": [{"id": "1:1", "lat": 1, "lon": 2, "x": 0, "y": 0, "matches": [
                    {"rule_index": 0, "antecedent_weight": 1.0, "strength": 0.6},
                    {"rule_index": 1, "antecedent_weight": 0.5, "strength": 0.45},
                    {"rule_index": 2, "antecedent_weight": 2 / 3, "strength": 0.6}]},
                    {"id": "2:2", "lat": 1, "lon": 2, "x": 0, "y": 0, "matches": []}]}
    points = ss.eligible_points(analysis)
    assert [p["id"] for p in points] == ["1:1"]
    assert points[0]["rule_index"] == 0 and points[0]["rule_count"] == 3   # same strength: more businesses wins


def test_weights_are_shared_among_used_criteria():
    w = ss.effective_weights({"rules": 30, "competition": 20, "roads": 20, "zoning": 15, "buildings": 15},
                             {"zoning": "gaza"})
    assert w["zoning"] == 0 and sum(w.values()) == pytest.approx(1)
    assert w["rules"] == pytest.approx(30 / 85)
    assert ss.effective_weights(full(0), {})["roads"] == pytest.approx(0.2)   # all zero: equal weights


def test_rank_orders_by_score_and_keeps_points_500_m_apart():
    points = [cell("0:0", full(0.9), x=0), cell("0:1", full(1.0), x=499), cell("0:2", full(0.8), x=999),
              cell("5:5", full(0.5)), cell("9:9", full(0.2))]
    ranked = ss.rank(points, ss.preset_for("cafes"), {})
    assert [p["id"] for p in ranked] == ["0:1", "0:2", "5:5", "9:9"]   # 0:0 is 499 m from 0:1: left out
    assert ranked[0]["score"] == 100.0 and ranked[2]["score"] == 50.0


def test_changing_weights_changes_the_order():
    a = cell("0:0", {**full(0), "roads": 1.0})
    b = cell("5:5", {**full(0), "zoning": 1.0})
    assert ss.rank([a, b], {"roads": 1}, {})[0]["id"] == "0:0"
    assert ss.rank([a, b], {"zoning": 1}, {})[0]["id"] == "5:5"


def test_top_n():
    cells = [cell(f"{3 * i}:0", full(i / 20)) for i in range(15)]
    assert len(ss.rank(cells, full(1), {})) == ss.TOP_N


@pytest.mark.parametrize("times, weight, neutral, dropped, expected", [
    (1.15, 0.3, [], 0, "high"), (1.14, 0.3, [], 0, "medium"), (1.3, 0.29, [], 0, "medium"),
    (1.3, 1.0, ["roads"], 0, "medium"), (1.3, 1.0, [], 1, "medium"),      # missing data: never high
    (1.05, 1.0, [], 0, "low"), (1.3, 0.1, [], 0, "low"),
    (1.3, 1.0, ["roads"], 1, "low"), (1.3, 1.0, ["roads", "zoning"], 0, "low")])
def test_labels(times, weight, neutral, dropped, expected):
    assert ss.label(cell("0:0", full(1), times, weight, neutral), dropped) == expected


def test_criteria_values_neutral_and_dropped():
    cells = [{**cell("0:0", {}, strength=0.8), "values": None}, {**cell("4:4", {}, strength=0.4), "values": None},
             {**cell("8:8", {}, strength=0.2), "values": None}]
    measured = {
        "0:0": {"area_m2": 1000, "competitor_m": 2000, "road_m": 0, "building_m2": 200, "lat": 1, "lon": 2},
        "4:4": {"area_m2": 1000, "competitor_m": 250, "road_m": 500, "building_m2": 100, "lat": 1, "lon": 2},
        "8:8": {"area_m2": 1000, "competitor_m": None, "road_m": 2000, "building_m2": 0, "lat": 1, "lon": 2}}
    zoning = {"0:0": {"zoned_m2": 1000, "land_m2": 800, "weighted_m2": 800, "main_zone": "تجاري"},   # 200 m² street
              "4:4": {"zoned_m2": 800, "land_m2": 800, "weighted_m2": 400, "main_zone": "سكن أ"},
              "8:8": {"zoned_m2": 100, "land_m2": 100, "weighted_m2": 0, "main_zone": "مقابر"}}
    out, dropped = ss.criteria(cells, measured, zoning, {})
    assert dropped == {}
    v = {c["id"]: c["values"] for c in out}
    assert v["0:0"] == {"rules": 1.0, "competition": 1.0, "roads": 1.0, "zoning": 1.0, "buildings": 1.0}
    assert v["4:4"]["rules"] == 0.5 and v["8:8"]["rules"] == 0.25          # relative to the strongest point
    assert v["4:4"]["competition"] == 0.25 and v["4:4"]["roads"] == 0.5 and v["4:4"]["zoning"] == 0.5
    assert v["4:4"]["buildings"] == 0.5
    assert v["8:8"]["competition"] == 1.0 and v["8:8"]["roads"] == 0.0     # no competitor at all: full marks
    assert v["8:8"]["buildings"] == 0.0                                       # no mapped building: 0, not neutral
    eight = next(c for c in out if c["id"] == "8:8")
    assert eight["neutral"] == ["zoning"] and v["8:8"]["zoning"] == ss.NEUTRAL


def test_criterion_without_data_is_dropped():
    cells = [{**cell(f"{3 * i}:0", {}), "values": None} for i in range(3)]
    measured = {c["id"]: {"area_m2": 1000, "competitor_m": 100, "road_m": 50, "building_m2": None, "lat": 1,
                          "lon": 2} for c in cells}
    out, dropped = ss.criteria(cells, measured, None, {"zoning": "gaza"})
    assert dropped == {"zoning": "gaza", "buildings": "too_few_points"}
    assert all(c["values"]["zoning"] is None and c["neutral"] == [] for c in out)


def test_apply_weights_builds_rows_and_layer():
    site = {"target": "cafes", "dropped": {}}
    ss.apply_weights(site, [cell("0:0", full(1)), cell("5:5", full(0.5))], {"rules": 50, "competition": 50}, "user")
    assert site["weights_source"] == "user" and site["effective_weights"]["rules"] == 0.5
    assert [r["rank"] for r in site["ranking"]] == [1, 2] and site["ranking"][0]["point_id"] == "0:0"
    assert site["ranking"][0]["antecedent_m"] == 100 and site["ranking"][0]["times_chance"] == 1.2   # weight .5
    layer = ss.layer_for(site)
    assert layer["kind"] == "site" and layer["geojson"]["features"][0]["geometry"]["type"] == "Point"
    assert layer["geojson"]["features"][0]["properties"]["rank"] == 1 and layer["circle_m"] == ss.CIRCLE_M
    assert ss.table_for(site)["kind"] == "site"
