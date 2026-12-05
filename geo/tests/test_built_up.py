"""Tests for buildings and roads: saving a download (agent/built_data.py) and measuring it
(geo/helpers.built_up) with small shapes whose answers we know. Needs PostGIS, no internet."""
import pytest

from agent import built_data
from geo import db
from geo import helpers as h

pytestmark = pytest.mark.usefixtures("postgis")

# Study area: a box of about 950 m x 1,110 m in Ramallah
AREA = h.box(35.200, 31.900, 35.210, 31.910)
INSIDE = h.box(35.2040, 31.9040, 35.2050, 31.9050)    # a "building" fully inside
HALF_OUT = h.box(35.2095, 31.9040, 35.2105, 31.9050)   # half inside (its inside point is on the edge)
OUTSIDE = h.box(35.2200, 31.9200, 35.2210, 31.9210)    # far away
BBOX = (31.89, 35.19, 31.93, 35.23)


@pytest.fixture(autouse=True)
def remove_test_downloads():
    """The fake downloads cover part of Ramallah: delete them after each test so the app never
    mistakes them for real OpenStreetMap data (buildings/roads go with them: ON DELETE CASCADE)."""
    yield
    remove_fixture()


def remove_fixture():
    db.query("DELETE FROM feature_fetch WHERE fetch_key = ANY(%(keys)s)",
             {"keys": [built_data._key(kind, BBOX) for kind in built_data.KINDS]})


def save_fixture():
    b_key = built_data.save("buildings", BBOX, [
        {"osm_id": "way/1", "building": "house", "levels": "3", "geometry": INSIDE},
        {"osm_id": "way/2", "building": "yes", "levels": "", "geometry": OUTSIDE}])
    r_key = built_data.save("roads", BBOX, [
        # crosses the whole box west -> east along latitude 31.905
        {"osm_id": "way/10", "highway": "primary", "name": "شارع", "name_en": "Street",
         "geometry": {"type": "LineString", "coordinates": [[35.195, 31.905], [35.215, 31.905]]}},
        {"osm_id": "way/11", "highway": "residential", "name": "", "name_en": "",
         "geometry": {"type": "LineString", "coordinates": [[35.230, 31.920], [35.231, 31.921]]}}])
    return b_key, r_key


def test_saved_download_is_found_for_a_smaller_box():
    save_fixture()
    found = built_data.saved("buildings", (31.90, 35.20, 31.91, 35.21), max_age_days=7)
    assert found and found["fetch_key"].startswith("buildings:")
    assert built_data.saved("buildings", (31.0, 35.0, 33.0, 36.0), max_age_days=7) is None  # not covered


def test_built_up_counts_areas_and_lengths():
    b_key, r_key = save_fixture()
    out = h.built_up(AREA, b_key, r_key)
    assert out["area_dunams"] == h.area_dunams(AREA)
    assert out["building_count"] == 1                                   # the outside one is not counted
    assert out["footprint_dunams"] == pytest.approx(h.area_dunams(INSIDE), abs=0.1)
    expected_pct = 100 * h.area_dunams(INSIDE) / h.area_dunams(AREA)
    assert out["coverage_percent"] == pytest.approx(expected_pct, abs=0.05)
    width_km = h.distance_m((31.905, 35.200), (31.905, 35.210)) / 1000  # only the part inside the box
    assert out["road_km"] == pytest.approx(width_km, abs=0.01)
    assert set(out["road_km_by_class"]) == {"primary"}
    assert out["buildings_map"]["type"] == "FeatureCollection" and len(out["buildings_map"]["features"]) == 1
    assert len(out["roads_map"]["features"]) == 1


def test_building_partly_outside_counts_only_inside_part():
    key = built_data.save("buildings", BBOX, [{"osm_id": "way/3", "building": "yes", "levels": "",
                                               "geometry": HALF_OUT}])
    out = h.built_up(AREA, key, None)
    assert out["footprint_dunams"] == pytest.approx(h.area_dunams(HALF_OUT) / 2, abs=0.1)
    assert out["road_km"] == 0 and out["road_km_by_class"] == {}


def test_empty_downloads():
    out = h.built_up(AREA, None, None)
    assert out["building_count"] == 0 and out["footprint_dunams"] == 0 and out["coverage_percent"] == 0
    assert out["buildings_map"]["features"] == []


def test_overlapping_footprints_are_counted_once():
    # the same outline mapped twice (a common OSM mistake) must not double the ground covered
    key = built_data.save("buildings", BBOX, [
        {"osm_id": "way/4", "building": "yes", "levels": "", "geometry": INSIDE},
        {"osm_id": "way/5", "building": "yes", "levels": "", "geometry": INSIDE}])
    out = h.built_up(AREA, key, None)
    assert out["building_count"] == 2
    assert out["footprint_dunams"] == pytest.approx(h.area_dunams(INSIDE), abs=0.1)


def test_nearest_road_and_buildings_near_it():
    b_key, r_key = save_fixture()
    # the "building" INSIDE spans latitudes 31.904-31.905, so it touches the road at 31.905
    road = h.nearest_road((31.9052, 35.2045), r_key)
    assert road["osm_id"] == "way/10" and road["distance_m"] == pytest.approx(22, abs=2)
    assert h.nearest_road((31.95, 35.30), r_key) is None                      # nothing within 300 m
    out = h.buildings_near_road(AREA, r_key, b_key, 100, osm_id="way/10")
    assert out["road_found"] and out["building_count"] == 1                  # OUTSIDE is far from the road
    assert out["road_km"] == pytest.approx(h.distance_m((31.905, 35.200), (31.905, 35.210)) / 1000, abs=0.01)
    assert out["buffer_map"]["type"] in ("Polygon", "MultiPolygon")
    by_name = h.buildings_near_road(AREA, r_key, b_key, 100, road_name="Street")
    assert by_name["building_count"] == 1
    assert not h.buildings_near_road(AREA, r_key, b_key, 100, road_name="غير موجود")["road_found"]
