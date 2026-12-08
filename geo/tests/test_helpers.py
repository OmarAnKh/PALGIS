"""Tests for geo/helpers.py (PostGIS) with small fixtures whose answers we know."""
import pytest

from geo import db
from geo import helpers as h

pytestmark = pytest.mark.usefixtures("postgis")  # every test here needs the database

RAMALLAH = (31.9038, 35.2034)


def test_distance_known_pair():
    # 0.01 degree of latitude is ~1,109 m near 32°N (geodesic value 1108.9 m)
    d = h.distance_m((31.90, 35.20), (31.91, 35.20))
    assert d == pytest.approx(1109, abs=5)
    # Ramallah centre -> Al-Bireh centre, about 1.5 km
    assert 1300 < h.distance_m(RAMALLAH, (31.9093, 35.2185)) < 1700


def test_circle_area():
    c = h.circle(*RAMALLAH, 1000)
    assert c["type"] == "Polygon"
    assert h.area_dunams(c) == pytest.approx(3141.6, rel=0.01)  # pi * 1000^2 m2 = 3,141.6 dunams


def test_bbox_centroid_and_buffer():
    c = h.circle(*RAMALLAH, 1000)
    min_lat, min_lon, max_lat, max_lon = h.bbox(c)
    assert min_lat < RAMALLAH[0] < max_lat and min_lon < RAMALLAH[1] < max_lon
    assert h.distance_m((min_lat, RAMALLAH[1]), (max_lat, RAMALLAH[1])) == pytest.approx(2000, abs=5)
    grown = h.bbox(c, margin_m=500)
    assert grown[0] < min_lat and grown[3] > max_lon
    lat, lon = h.centroid(c)
    assert h.distance_m((lat, lon), RAMALLAH) < 1
    assert h.area_dunams(h.buffer(c, 1000)) == pytest.approx(3.14159 * 2000 ** 2 / 1000, rel=0.01)


def test_within_and_nearest():
    area = h.circle(*RAMALLAH, 500)
    facilities = [
        {"name": "A", "type": "schools", "lat": 31.9040, "lon": 35.2034},   # ~22 m
        {"name": "B", "type": "schools", "lat": 31.9080, "lon": 35.2034},   # ~466 m
        {"name": "C", "type": "schools", "lat": 31.9200, "lon": 35.2034},   # ~1.8 km
    ]
    assert [f["name"] for f in h.facilities_within(area, facilities)] == ["A", "B"]
    assert [f["name"] for f in h.facilities_near(area, facilities, 1500)] == ["A", "B", "C"]
    near = h.nearest(RAMALLAH, facilities, 2)
    assert [f["name"] for f in near] == ["A", "B"]
    assert near[0]["distance_m"] == pytest.approx(22, abs=2)
    assert h.facilities_within(area, []) == [] and h.nearest(RAMALLAH, []) == []


def test_dedupe_same_name_and_point_in_area():
    facilities = [
        {"name": "مدرسة البيرة", "type": "schools", "lat": 31.9100, "lon": 35.2100},
        {"name": "مدرسةُ البيرة", "type": "schools", "lat": 31.9105, "lon": 35.2100},   # 55 m, same name
        {"name": "", "type": "schools", "lat": 31.9200, "lon": 35.2200,
         "bounds": [31.9195, 35.2195, 31.9205, 35.2205]},                              # area
        {"name": "مدرسة الأمل", "type": "schools", "lat": 31.9201, "lon": 35.2201},     # point inside it
        {"name": "مدرسة البيرة", "type": "health", "lat": 31.9100, "lon": 35.2100},     # other type
    ]
    out = h.dedupe_facilities(facilities)
    assert len(out) == 3
    assert any(f["name"] == "مدرسة الأمل" and f.get("bounds") for f in out)  # name copied to the area


def test_coverage_gap_simple_square():
    # 2 km x 2 km square (in lon/lat), one facility in the centre, 500 m distance
    lat, lon = RAMALLAH
    min_lat, min_lon, max_lat, max_lon = h.bbox(h.circle(lat, lon, 1000))  # ~2 km square around the centre
    square = h.box(min_lon, min_lat, max_lon, max_lat)
    result = h.coverage_gap(square, [{"name": "X", "type": "health", "lat": lat, "lon": lon}], 500)
    served = 3.14159 * 500 ** 2 / 1000
    assert result["area_dunams"] == pytest.approx(4000, rel=0.02)
    assert result["gap_dunams"] == pytest.approx(result["area_dunams"] - served, rel=0.02)
    assert 0 < result["gap_percent"] < 100
    assert result["gap"]["type"] == "Polygon" and len(result["gap"]["coordinates"]) == 2  # square with a hole
    assert result["served"]["type"] == "Polygon"


def test_coverage_gap_uses_facility_outside_area():
    lat, lon = RAMALLAH
    area = h.circle(lat, lon, 300)
    outside = {"name": "out", "type": "health", "lat": lat + 0.004, "lon": lon}  # ~440 m away, outside area
    covered = h.coverage_gap(area, [outside], 1000)
    assert covered["gap_dunams"] == 0 and covered["gap"] is None
    none = h.coverage_gap(area, [], 1000)
    assert none["gap_percent"] == 100 and none["served"] is None


def test_boundary_saved_in_postgis(monkeypatch):
    """Nominatim is faked: the polygon is stored in the boundaries table and read back from it."""
    square = h.box(35.19, 31.89, 35.22, 31.92)
    calls = []

    def fake_nominatim(params):
        calls.append(params)
        return [{"geojson": square, "category": "boundary", "type": "administrative", "addresstype": "town"}]

    monkeypatch.setattr(h, "_nominatim", fake_nominatim)
    loc = {"pcbs_code": "TEST-BOUNDARY", "name_en": "Test", "name_ar": "تجربة", "lat": 31.905, "lon": 35.205}
    db.query("DELETE FROM boundaries WHERE locality_key = 'TEST-BOUNDARY'")
    try:
        first = h.get_locality_boundary(loc)
        again = h.get_locality_boundary(loc)
        assert first["approximate"] is False and first["geometry"]["type"] == "MultiPolygon"
        assert again == first and len(calls) == 1  # second time it comes from PostGIS
    finally:
        db.query("DELETE FROM boundaries WHERE locality_key = 'TEST-BOUNDARY'")


def test_only_town_outlines_are_taken():
    """A bank, a street or the whole governorate near the town is NOT its outline (Bethlehem got a 10-dunam
    polygon when the search text "Bethlehem, Palestine" matched things named "Palestine")."""
    loc = {"name_en": "Bethlehem (Beit Lahm)", "name_ar": "بيت لحم"}
    assert h._boundary_queries(loc) == ["Bethlehem", "Beit Lahm", "بيت لحم"]
    assert not h._is_locality_outline({"category": "amenity", "type": "bank", "addresstype": "amenity"})
    assert not h._is_locality_outline({"category": "highway", "type": "residential", "addresstype": "road"})
    assert not h._is_locality_outline({"category": "boundary", "type": "administrative",
                                       "addresstype": "state_district"})
    assert h._is_locality_outline({"category": "boundary", "type": "administrative", "addresstype": "town"})
    assert h._is_locality_outline({"category": "place", "type": "town", "addresstype": "town"})
    assert h._is_locality_outline({"category": "landuse", "type": "residential", "addresstype": "suburb"})


def test_per_1000():
    assert h.per_1000(12, 40000) == 0.3
    assert h.per_1000(3, 0) is None
