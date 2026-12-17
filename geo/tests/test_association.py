"""Hand-calculated metrics, Apriori pruning and candidate evidence."""
import pytest

from geo.association import candidate_cells, mine_rules


def rule_for(rules, a, b):
    return next(r for r in rules if r["antecedent"] == a and r["consequent"] == b)


def test_metrics_include_empty_baskets_and_are_directional():
    baskets = [{"cafe", "salon"}, {"cafe", "salon"}, {"cafe"}, {"cafe"}, set()]
    rules = mine_rules(baskets, min_support=.1, min_confidence=0, min_lift=0, min_count=2)
    forward, reverse = rule_for(rules, ["cafe"], "salon"), rule_for(rules, ["salon"], "cafe")
    assert forward["support"] == pytest.approx(.4)
    assert forward["confidence"] == pytest.approx(.5)
    assert reverse["confidence"] == 1
    assert forward["lift"] == pytest.approx(1.25)
    assert forward["count"] == 2 and forward["antecedent_count"] == 4


def test_three_item_rules_and_minimum_count():
    baskets = [{"a", "b", "c"}] * 3 + [{"a"}] * 2 + [set()] * 5
    rules = mine_rules(baskets, .1, .5, 1, 3)
    assert rule_for(rules, ["a", "b"], "c")["confidence"] == 1
    assert mine_rules(baskets, .1, .5, 1, 4) == []
    assert mine_rules([], min_count=2) == []


def test_common_consequent_is_not_a_strong_association():
    baskets = [{"a", "b"}] * 4 + [{"b"}] * 4 + [{"a"}, set()]
    # confidence .8, but lift 1: B is equally common overall.
    assert mine_rules(baskets, .1, .6, 1.1, 2) == []


def test_candidates_exclude_existing_target_and_preserve_competitor_distance():
    rules = [{"antecedent": ["cafe"], "consequent": "salon", "lift": 2},
             {"antecedent": ["cafe", "bakery"], "consequent": "salon", "lift": 3}]
    cells = [{"id": "1", "items": ["cafe", "salon"]},
             {"id": "2", "items": ["cafe", "bakery"], "nearest_target_m": 12},
             {"id": "3", "items": []}]
    assert candidate_cells(cells, rules, "salon") == [
        {"cell_id": "2", "rule_indices": [0, 1], "nearest_target_m": 12}]


def test_independent_rule_does_not_recommend_locations():
    cells = [{'id': '1', 'items': ['cafe']}]
    rules = [{'antecedent': ['cafe'], 'consequent': 'salon', 'lift': 1}]
    assert candidate_cells(cells, rules, 'salon') == []


def test_geographic_holdout_does_not_use_target_in_baseline():
    from geo.association import evaluate_holdout
    cells = [{'id': f'{x}:{y}', 'items': ['a', 'target'] if y < 2 else ['a']}
             for x in range(15) for y in range(5)]
    result = evaluate_holdout(cells, 'target', min_lift=0, min_confidence=0, min_count=2)
    assert result['status'] == 'ok'
    assert result['train_cells'] + result['test_cells'] + result['excluded_cells'] == len(cells)
    assert result['precision'] == pytest.approx(.4)
    assert result['baseline_precision'] == pytest.approx(.4)
    assert evaluate_holdout([], 'target')['status'] == 'insufficient_data'
