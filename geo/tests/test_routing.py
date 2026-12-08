"""Tests for the fastest route (geo/routing.py, pgRouting) on a tiny made-up road network whose answers
we know. Needs PostGIS with pgRouting, no internet. The fake roads lie far outside Palestine
(lat 30.00, lon 34.00), so they can never be used for a real question, and are deleted after each test.

        E (34.010, 30.003)                       primary road A-E-C: a detour, but fast (55 km/h)
       /  \\
      A----C   (lat 30.000)                     residential road A-C: straight, but slow (25 km/h)
      |                                         residential road A-F, from the junction A
      F (34.000, 29.990)
   the "bridge" X crosses A-C at (34.015, 30.000) WITHOUT a shared point: it must not connect
   a small road far away (34.040, 30.040) is not connected to the rest
"""
import pytest

from agent import built_data
from geo import db, routing

pytestmark = pytest.mark.usefixtures("postgis")

BBOX = (29.98, 33.99, 30.05, 34.05)
A, C, E, F = (30.000, 34.000), (30.000, 34.020), (30.003, 34.010), (29.990, 34.000)   # (lat, lon)


def line(*points):
    """GeoJSON line from (lat, lon) points."""
    return {"type": "LineString", "coordinates": [[lon, lat] for lat, lon in points]}


ROADS = [
    {"osm_id": "way/1", "highway": "primary", "name": "الشارع الرئيسي", "name_en": "Main Street",
     "geometry": line(A, E, C)},
    {"osm_id": "way/2", "highway": "residential", "name": "الشارع المستقيم", "name_en": "Straight Street",
     "geometry": line(A, C)},
    {"osm_id": "way/3", "highway": "residential", "name": "", "name_en": "", "geometry": line(A, F)},
    {"osm_id": "way/4", "highway": "primary", "name": "جسر", "name_en": "Bridge",
     "geometry": line((29.995, 34.015), (30.005, 34.015))},
    {"osm_id": "way/5", "highway": "residential", "name": "", "name_en": "",
     "geometry": line((30.040, 34.040), (30.041, 34.041))},
]


@pytest.fixture
def roads_key():
    if not db.has_pgrouting():
        pytest.skip("pgRouting is not installed in this database")
    key = built_data.save("roads", BBOX, ROADS)
    yield key
    db.query("DELETE FROM feature_fetch WHERE fetch_key = %(key)s", {"key": key})   # edges/nodes go too


def test_network_is_built_once(roads_key):
    first = routing.build_network(roads_key)
    assert first["built"] and first["edges"] == 6      # A-E, E-C, A-C, A-F, bridge, far road
    assert routing.build_network(roads_key)["built"] is False


def test_fastest_route_takes_the_faster_detour(roads_key):
    route = routing.fastest_route(roads_key, A, [C])
    assert route["found"]
    # the detour A-E-C is about 2.04 km (the straight road is 1.93 km, but slower)
    assert 2.0 < route["distance_km"] < 2.1
    assert 2.1 < route["minutes"] < 2.4                  # 2.04 km at 55 km/h ≈ 2.2 minutes
    assert [s["name_en"] for s in route["streets"]] == ["Main Street"]
    assert route["line"]["type"] in ("LineString", "MultiLineString")


def test_roads_that_only_cross_are_not_joined(roads_key):
    routing.build_network(roads_key)
    crossing = round(34.015 * 1e7) * 1_000_000_000 + round(30.000 * 1e7)
    assert db.one("SELECT 1 AS x FROM road_nodes WHERE fetch_key = %(k)s AND id = %(id)s",
                  {"k": roads_key, "id": crossing}) is None
    bridge = db.one("SELECT bool_or(in_main) AS main FROM road_nodes WHERE fetch_key = %(k)s "
                    "AND ST_X(geom) = 34.015", {"k": roads_key})
    assert bridge["main"] is False                       # the bridge is its own small network


def test_the_quickest_of_several_destinations_is_chosen(roads_key):
    route = routing.fastest_route(roads_key, A, [C, F])
    # F is nearer (1.1 km on a residential road, 25 km/h ≈ 2.7 min) but C is quicker (2 km at 55 km/h ≈ 2.2 min)
    assert route["end_index"] == 0


def test_points_far_from_the_network(roads_key):
    assert routing.fastest_route(roads_key, (30.030, 34.030), [C]) == \
        {"found": False, "reason": "start_far_from_road"}
    # the far road exists but is not connected to the main network: no end on it
    assert routing.fastest_route(roads_key, A, [(30.0405, 34.0405)])["reason"] == "end_far_from_road"


def test_start_and_end_at_the_same_junction(roads_key):
    route = routing.fastest_route(roads_key, A, [(30.0001, 34.0001)])
    assert route["found"] and route["distance_km"] == 0.0


def test_street_list_joins_pieces_of_the_same_street():
    pieces = [{"name": "أ", "name_en": "A", "length_m": 100}, {"name": "أ", "name_en": "A", "length_m": 150},
              {"name": "", "name_en": "", "length_m": 40}, {"name": "ب", "name_en": "B", "length_m": 1000}]
    assert routing.street_list(pieces) == [{"name": "أ", "name_en": "A", "km": 0.25},
                                           {"name": "", "name_en": "", "km": 0.04},
                                           {"name": "ب", "name_en": "B", "km": 1.0}]
