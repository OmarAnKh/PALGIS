"""geo/palestine.py: where a point is (West Bank / Gaza Strip / outside) and clipping downloads to
Palestine. Needs PostGIS (the outlines come from geo/data/palestine_regions.geojson, no internet)."""
import pytest

from agent import built_data, osm_data
from geo import db, palestine

pytestmark = pytest.mark.usefixtures("postgis")


def test_region_of_known_points():
    assert palestine.region_of(31.9038, 35.2034) == "WB"     # Ramallah
    assert palestine.region_of(32.2211, 35.2544) == "WB"     # Nablus
    assert palestine.region_of(31.5326, 35.0998) == "WB"     # Hebron
    assert palestine.region_of(31.5017, 34.4668) == "GZ"     # Gaza city
    assert palestine.region_of(32.0853, 34.7818) is None     # Tel Aviv
    assert palestine.region_of(31.9539, 35.9106) is None     # Amman
    assert palestine.in_palestine(31.7054, 35.2024)          # Bethlehem


def test_every_locality_is_in_palestine():
    from pcbs_server.server import LOCALITIES
    outside = [r.name_en for r in LOCALITIES.itertuples() if not palestine.in_palestine(float(r.lat), float(r.lon))]
    assert outside == []


def test_clip_removes_roads_and_facilities_outside_and_cuts_crossing_roads():
    bbox = (31.80, 34.95, 31.95, 35.10)          # west of Ramallah, across the Green Line
    roads = [
        {"osm_id": "way/91", "highway": "primary", "name": "", "name_en": "inside",
         "geometry": {"type": "LineString", "coordinates": [[35.05, 31.90], [35.06, 31.91]]}},
        {"osm_id": "way/92", "highway": "primary", "name": "", "name_en": "outside",
         "geometry": {"type": "LineString", "coordinates": [[34.96, 31.90], [34.97, 31.91]]}},
        {"osm_id": "way/93", "highway": "primary", "name": "", "name_en": "crossing",
         "geometry": {"type": "LineString", "coordinates": [[34.95, 31.90], [35.06, 31.90]]}},
    ]
    key = built_data.save("roads", bbox, roads, clip=True)
    try:
        rows = db.query("SELECT osm_id, name_en, ST_XMin(geom) AS west FROM roads WHERE fetch_key = %(k)s "
                        "ORDER BY osm_id", {"k": key})
        names = {r["name_en"] for r in rows}
        assert names == {"inside", "crossing"}
        crossing = [r for r in rows if r["name_en"] == "crossing"]
        assert all(r["osm_id"].startswith("way/93#") and r["west"] > 34.97 for r in crossing)  # cut at the line
    finally:
        db.query("DELETE FROM feature_fetch WHERE fetch_key = %(k)s", {"k": key})

    facilities = [{"name": "in", "type": "pharmacies", "lat": 31.90, "lon": 35.05, "osm_id": "node/91"},
                  {"name": "out", "type": "pharmacies", "lat": 31.90, "lon": 34.96, "osm_id": "node/92"}]
    try:
        assert osm_data.preload("pharmacies", bbox, facilities) == 1
    finally:
        db.query("DELETE FROM osm_fetch WHERE fetch_key = %(k)s", {"k": osm_data._bbox_key("pharmacies", bbox)})
