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
                  'support': .1, 'confidence': .6, 'lift': 2, 'count': 6}],
                  'cells': [{'id': 'one'}], 'candidates': [{'cell_id': 'one'}]}
    monkeypatch.setattr(association, 'analyze', lambda *args, **kwargs: calculated.copy())
    tool = next(t for t in build_local_tools(None, session) if t.name == 'spatial_associations')
    result = json.loads(asyncio.run(tool.ainvoke({'categories': ['cafes', 'hairdressers'], 'target': 'hairdressers'})))
    assert result['candidate_cell_count'] == 1 and result['rules'][0]['city_cells_with_rule'] == 6
    assert result['rules'][0]['support_percent'] == 10.0 and result['rules'][0]['confidence_percent'] == 60.0
    assert 'cells' not in result
    assert session.view['association']['cells'] == [{'id': 'one'}]
    assert session.log.entries[-1]['tool'] == 'spatial_associations'


def test_tool_requires_area():
    tool = next(t for t in build_local_tools(None, Session()) if t.name == 'spatial_associations')
    result = json.loads(asyncio.run(tool.ainvoke({})))
    assert result['status'] != 'ok'
