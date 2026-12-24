import asyncio
import json

from agent.session import Session
from agent.tools import build_local_tools
from geo import association


def test_tool_uses_calculated_evidence_and_stores_full_map(monkeypatch):
    session = Session()
    session.study_area = {'geometry': {'type': 'Polygon'}, 'name': 'اختبار', 'name_en': 'Test'}
    # Avoid a real region lookup: this test checks the tool contract, not GIS.
    monkeypatch.setattr('agent.tools.palestine.region_of', lambda *args: 'WB')
    session.study_area['bbox'] = (31.8, 35.1, 32, 35.3)
    session.study_area['locality'] = None
    session.study_area['point'] = (31.9, 35.2)
    calculated = {'status': 'ok', 'rules': [{'antecedent': ['cafes'], 'consequent': 'hairdressers',
                  'support': .1, 'confidence': .6, 'lift': 2, 'count': 6, 'times_chance': 1.4, 'area_count': 1}],
                  'points': [{'id': 'one', 'lat': 1, 'lon': 2, 'own': ['cafes'], 'weights': {'cafes': 1},
                              'near': {}, 'x': 0, 'y': 0}],
                  'candidates': [{'id': '1:1', 'lat': 1, 'lon': 2, 'x': 0, 'y': 0, 'nearest_target_m': None,
                                  'matches': [{'rule_index': 0, 'antecedent_weight': 1, 'strength': .6}]}]}
    monkeypatch.setattr(association, 'analyze', lambda *args, **kwargs: calculated.copy())
    tool = next(t for t in build_local_tools(None, session) if t.name == 'spatial_associations')
    result = json.loads(asyncio.run(tool.ainvoke({'categories': ['cafes', 'hairdressers'], 'target': 'hairdressers'})))
    assert result['candidate_point_count'] == 1 and result['rules'][0]['city_businesses_with_rule'] == 6
    assert result['rules'][0]['weighted_support_percent'] == 10.0
    assert result['rules'][0]['weighted_confidence_percent'] == 60.0 and result['rules'][0]['times_chance'] == 1.4
    assert result['rules'][0]['area_businesses_with_rule'] == 1
    assert 'points' not in result and 'candidates' not in result
    assert session.view['association']['points'][0]['id'] == 'one'
    assert session.view['association']['candidates'] == [{'lat': 1, 'lon': 2, 'rule_index': 0, 'strength': .6}]
    assert session.log.entries[-1]['tool'] == 'spatial_associations'


def test_tool_requires_area():
    tool = next(t for t in build_local_tools(None, Session()) if t.name == 'spatial_associations')
    result = json.loads(asyncio.run(tool.ainvoke({})))
    assert result['status'] != 'ok'
