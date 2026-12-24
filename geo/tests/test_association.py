"""Hand-calculated IDW weights, weighted Apriori metrics, candidate points and the holdout."""
import pytest

from geo.association import basket_weights, candidate_points, evaluate_holdout, idw_weight, mine_rules


def rule_for(rules, a, b):
    return next(r for r in rules if r["antecedent"] == a and r["consequent"] == b)


@pytest.mark.parametrize("d, radius, expected", [
    (0, 500, 1.0), (50, 500, 1.0), (100, 500, 0.5), (250, 500, 0.2), (500, 500, 0.1),   # 50 / d, capped at 1
    (500.1, 500, 0.0), (300, 250, 0.0), (1000, 1000, 0.05), (None, 500, 0.0)])          # beyond the radius: 0
def test_idw_weight(d, radius, expected):
    assert idw_weight(d, radius) == pytest.approx(expected)


def test_basket_weights_own_category_counts_one():
    weights = basket_weights(["cafes"], {"cafes": 300, "banks": 100, "schools": 900}, ["cafes", "banks", "schools"],
                             500)
    assert weights == {"cafes": 1.0, "banks": 0.5}          # schools: farther than the radius


def test_weighted_metrics_by_hand():
    baskets = [{"a": 1, "b": 0.5}, {"a": 1, "b": 1}, {"a": 1}, {"b": 0.2}, {}]
    rules = mine_rules(baskets, min_support=.1, min_confidence=0, min_lift=0, min_count=2)
    forward, reverse = rule_for(rules, ["a"], "b"), rule_for(rules, ["b"], "a")
    # w(a) = 3, w(b) = 1.7, w(a+b) = min(1, .5) + min(1, 1) = 1.5, n = 5
    assert forward["support"] == pytest.approx(1.5 / 5)
    assert forward["confidence"] == pytest.approx(1.5 / 3)
    assert forward["lift"] == pytest.approx((1.5 / 3) / (1.7 / 5))
    assert reverse["confidence"] == pytest.approx(1.5 / 1.7)
    assert forward["leverage"] == pytest.approx(.3 - .6 * .34)
    assert forward["count"] == 2 and forward["antecedent_count"] == 3 and forward["consequent_count"] == 3


def test_three_item_rules_and_minimum_count():
    baskets = [{"a": 1, "b": 1, "c": 1}] * 3 + [{"a": 1}] * 2 + [{}] * 5
    rules = mine_rules(baskets, .1, .5, 1, 3)
    assert rule_for(rules, ["a", "b"], "c")["confidence"] == 1
    assert mine_rules(baskets, .1, .5, 1, 4) == []
    assert mine_rules([], min_count=2) == []


def test_candidates_need_a_matching_rule_and_no_target_within_100_m():
    rules = [{"antecedent": ["cafes"], "consequent": "salon", "confidence": .8},
             {"antecedent": ["cafes", "banks"], "consequent": "salon", "confidence": .9}]
    samples = [
        {"id": "1:1", "lat": 1, "lon": 2, "x": 0, "y": 0, "near": {"cafes": 100, "salon": 90},
         "weights": {"cafes": .5, "salon": .56}},                                  # salon 90 m away: has it
        {"id": "2:2", "lat": 1, "lon": 2, "x": 0, "y": 0, "near": {"cafes": 100, "banks": 250, "salon": 400},
         "weights": {"cafes": .5, "banks": .2, "salon": .125}},
        {"id": "3:3", "lat": 1, "lon": 2, "x": 0, "y": 0, "near": {}, "weights": {}}]
    result = candidate_points(samples, rules, "salon")
    assert [c["id"] for c in result] == ["2:2"] and result[0]["nearest_target_m"] == 400
    assert [m["strength"] for m in result[0]["matches"]] == pytest.approx([.8 * .5, .9 * .2])


def test_geographic_holdout_splits_on_x_and_leaves_a_gap():
    baskets = []
    for i in range(60):
        has_target = i % 2 == 0
        baskets.append({"id": str(i), "x": i * 100.0, "own": ["a"], "near": {"target": 50} if has_target else {},
                        "weights": {"a": 1, "target": 1} if has_target else {"a": 1}})
    result = evaluate_holdout(baskets, "target", radius_m=500, min_lift=0, min_confidence=0, min_count=2)
    assert result["status"] == "ok"
    assert result["train_baskets"] + result["test_baskets"] + result["excluded_baskets"] == len(baskets)
    assert result["excluded_baskets"] >= 9                    # two radii (1,000 m) of businesses left out
    assert result["precision"] == pytest.approx(result["baseline_precision"])
    assert evaluate_holdout([], "target")["status"] == "insufficient_data"
