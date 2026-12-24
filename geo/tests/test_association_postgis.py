"""Real PostGIS checks with isolated synthetic data, rolled back after each test."""
import json

import pytest

from geo import db
from geo.association import _analyze
from geo.business_categories import CATALOG_VERSION


@pytest.fixture
def scene(postgis):
    with db.transaction() as conn:
        with conn.transaction(force_rollback=True):
            # Aligned 5 by 5 cells in UTM 36N; deliberately synthetic test geometry.
            geometry = conn.execute("SELECT ST_AsGeoJSON(ST_Transform("
                                    "ST_MakeEnvelope(500000,3500000,502500,3502500,32636),4326), 12)::json AS g").fetchone()["g"]
            snapshot = conn.execute("""
                INSERT INTO business_snapshots (downloaded_at, source, catalog_version, categories, coverage)
                VALUES (now(), 'synthetic test only', %s, ARRAY['cafes','hairdressers'],
                        ST_Multi(ST_Transform(ST_MakeEnvelope(499000,3499000,504000,3504000,32636),4326)))
                RETURNING id
            """, (CATALOG_VERSION,)).fetchone()["id"]

            def point(osm_id, category, x, y):
                conn.execute("""INSERT INTO business_points (snapshot_id, osm_id, category, tags, geom)
                    VALUES (%s, %s, %s, '{}', ST_Transform(ST_SetSRID(ST_Point(%s,%s),32636),4326))""",
                             (snapshot, osm_id, category, x, y))

            yield conn, geometry, point


def run(conn, geometry, shift=0, target=None):
    return _analyze(conn, geometry, ['cafes', 'hairdressers'], 500, .01, 0, 0, 2, target, shift)


def test_grid_empty_cells_edge_assignment_and_competitor_outside_area(scene):
    conn, geometry, point = scene
    point('node/1', 'cafes', 500250, 3500250)
    point('node/2', 'hairdressers', 500260, 3500260)
    point('node/3', 'cafes', 500750, 3500250)
    point('node/4', 'hairdressers', 500760, 3500260)
    point('node/5', 'cafes', 502250, 3500250)
    # Outside study area, just 10 metres beyond the candidate cell boundary.
    point('node/6', 'hairdressers', 502510, 3500250)
    result = run(conn, geometry, target='hairdressers')
    assert result['status'] == 'ok'
    assert result['cell_count'] == 25
    assert result['empty_cell_count'] == 22
    assert sum(c['object_count'] for c in result['cells']) == 5
    assert len(result['rules']) == 1
    assert result['rules'][0]['count'] == 2
    assert result['rules'][0]['support'] == pytest.approx(2 / 25)
    assert len(result['candidates']) == 1
    assert result['candidates'][0]['nearest_target_m'] == pytest.approx(10, abs=1)


def test_shift_and_same_osm_object_count_once(scene):
    conn, geometry, point = scene
    point('node/7', 'cafes', 500500, 3500500)
    result = run(conn, geometry)
    assert sum(c['object_count'] for c in result['cells']) == 1
    assert sum(c['object_count'] for c in run(conn, geometry, shift=.5)['cells']) == 1
    # Only the selected categories are counted, including zero for hairdressers.
    assert result['category_counts'] == {'cafes': 1, 'hairdressers': 0}


def test_tiny_area_and_invalid_polygon(scene):
    conn, _, _ = scene
    tiny = conn.execute("SELECT ST_AsGeoJSON(ST_Transform("
                        "ST_MakeEnvelope(500001,3500001,500100,3500100,32636),4326),12)::json AS g").fetchone()['g']
    assert run(conn, tiny)['status'] == 'insufficient_data'
    with pytest.raises(ValueError, match='polygon'):
        run(conn, {'type': 'Point', 'coordinates': [33, 32]})


def test_city_rules_are_applied_to_a_small_area(scene):
    """Rules come from the stored big-city baskets, not from the (tiny) study area itself."""
    conn, geometry, point = scene
    point('node/20', 'cafes', 500250, 3500250)                    # one cell with a cafe, no hairdresser
    cities = {"cities": [{"pcbs_code": "1", "name": "مدينة", "name_en": "City", "population": 50000}],
              "baskets": [["cafes", "hairdressers"]] * 6 + [["cafes"]] * 2 + [[]] * 12}
    result = _analyze(conn, geometry, ['cafes', 'hairdressers'], 500, .01, 0, 0, 2, 'hairdressers', 0, cities)
    assert result['status'] == 'ok' and result['rule_source']['kind'] == 'cities'
    assert result['rule_source']['cell_count'] == 20
    assert result['rules'][0]['count'] == 6 and result['rules'][0]['antecedent'] == ['cafes']
    assert len(result['candidates']) == 1                          # the cafe cell of the study area
    local = run(conn, geometry, target='hairdressers')
    assert local['rule_source']['kind'] == 'local' and local['rules'] == []
