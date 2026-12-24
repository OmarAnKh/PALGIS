"""Real PostGIS checks with isolated synthetic data, rolled back after each test."""
import pytest

from geo import db
from geo.association import _analyze
from geo.business_categories import CATALOG_VERSION


@pytest.fixture
def scene(postgis):
    with db.transaction() as conn:
        with conn.transaction(force_rollback=True):
            # A 2.5 km square in UTM 36N; deliberately synthetic test geometry.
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


def run(conn, geometry, target=None, cities=None):
    return _analyze(conn, geometry, ['cafes', 'hairdressers'], 500, .01, 0, 0, 2, target, cities)


def by_id(result):
    return {p["id"]: p for p in result["points"]}


def test_idw_baskets_with_neighbours_outside_the_area(scene):
    conn, geometry, point = scene
    point('node/1', 'cafes', 500250, 3500250)
    point('node/2', 'hairdressers', 500350, 3500250)      # 100 m from node/1
    point('node/3', 'cafes', 501250, 3500250)             # 900 m from node/2: beyond the radius
    point('node/5', 'cafes', 502250, 3500250)
    point('node/6', 'hairdressers', 502510, 3500250)      # outside the area, 260 m from node/5
    result = run(conn, geometry)
    points = by_id(result)
    assert result['basket_count'] == 4 and 'node/6' not in points           # not a basket, but a neighbour
    assert points['node/1']['weights'] == pytest.approx({'cafes': 1, 'hairdressers': .5}, abs=1e-3)
    assert points['node/2']['weights'] == pytest.approx({'cafes': .5, 'hairdressers': 1}, abs=1e-3)
    assert points['node/3']['weights'] == {'cafes': 1}
    assert points['node/5']['weights']['hairdressers'] == pytest.approx(50 / 260, abs=1e-3)
    assert result['category_counts'] == {'cafes': 3, 'hairdressers': 1}


def test_same_object_is_one_basket_and_not_its_own_neighbour(scene):
    conn, geometry, point = scene
    point('node/7', 'cafes', 500500, 3500500)
    point('node/7', 'hairdressers', 500500, 3500500)      # one OSM object with two categories
    result = run(conn, geometry)
    assert result['basket_count'] == 1
    assert result['points'][0]['own'] == ['cafes', 'hairdressers']


def test_tiny_area_and_invalid_polygon(scene):
    conn, geometry, point = scene
    point('node/8', 'cafes', 500500, 3500500)
    assert run(conn, geometry)['status'] == 'insufficient_data'               # local rules need 20 businesses
    with pytest.raises(ValueError, match='polygon'):
        run(conn, {'type': 'Point', 'coordinates': [33, 32]})


def test_city_rules_chance_test_and_candidate_points(scene):
    """Rules come from the stored big-city baskets (and must beat chance); candidates are sample points."""
    conn, geometry, point = scene
    point('node/1', 'cafes', 500250, 3500250)
    point('node/2', 'hairdressers', 500350, 3500250)
    cities = {"cities": [{"pcbs_code": "1", "name": "مدينة", "name_en": "City", "population": 50000}],
              "baskets": [{"id": f"a{i}", "own": ["cafes"], "near": {"hairdressers": 50}} for i in range(6)]
              + [{"id": f"b{i}", "own": ["cafes"], "near": {}} for i in range(2)]
              + [{"id": f"c{i}", "own": ["schools"], "near": {}} for i in range(12)],
              "chance": {"500": {"cafes=>hairdressers": [1.0, 1.05]}}}
    result = run(conn, geometry, 'hairdressers', cities)
    assert result['status'] == 'ok' and result['rule_source']['kind'] == 'cities'
    assert result['rule_source']['basket_count'] == 20
    rule = result['rules'][0]
    assert rule['antecedent'] == ['cafes'] and rule['count'] == 6
    assert rule['confidence'] == pytest.approx(.75) and rule['lift'] == pytest.approx(2.5)
    assert rule['times_chance'] == pytest.approx(2.5) and rule['area_count'] == 2
    assert result['sample_spacing_m'] == 100
    candidates = {c['id']: c for c in result['candidates']}
    # the sample point ON the cafe has the hairdresser 100 m away: not a candidate
    assert not any(abs(c['x'] - 500250) < 1 and abs(c['y'] - 3500250) < 1 for c in candidates.values())
    west = next(c for c in candidates.values() if abs(c['x'] - 500150) < 1 and abs(c['y'] - 3500250) < 1)
    assert west['matches'][0]['strength'] == pytest.approx(.75 * .5, abs=1e-3)   # cafe 100 m away: weight .5
    cities['chance']['500']['cafes=>hairdressers'] = [2.0, 3.0]                  # shuffles beat it: dropped
    assert run(conn, geometry, 'hairdressers', cities)['rules'] == []
