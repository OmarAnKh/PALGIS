"""geo/osm_extract.py turns osmium's GeoJSON into the same dicts as the Overpass helper (offline: the osmium
output is faked)."""
from geo import osm_extract as X


def fake(monkeypatch, features):
    monkeypatch.setattr(X, "_features", lambda name, filters, source: features)
    monkeypatch.setattr(X, "_palestine_box", lambda: None)


def test_ids_like_overpass():
    assert X._osm_id({"id": "n5"}) == "node/5"
    assert X._osm_id({"id": "w7"}) == "way/7"
    assert X._osm_id({"id": "a14"}) is None              # area made from way 7: the way itself is used
    assert X._osm_id({"id": "a15"}) == "relation/7"      # area made from relation 7


def test_facilities_points_and_areas(monkeypatch):
    square = [[35.0, 31.0], [35.2, 31.0], [35.2, 31.2], [35.0, 31.2], [35.0, 31.0]]
    fake(monkeypatch, [
        {"id": "n1", "geometry": {"type": "Point", "coordinates": [35.1, 31.1]},
         "properties": {"amenity": "school", "name": "مدرسة", "name:en": "School"}},
        {"id": "w2", "geometry": {"type": "LineString", "coordinates": square}, "properties": {"amenity": "school"}},
        {"id": "a4", "geometry": {"type": "MultiPolygon", "coordinates": [[square]]},
         "properties": {"amenity": "school"}},                              # copy of way 2: skipped
        {"id": "n3", "geometry": {"type": "Point", "coordinates": [35.0, 31.0]},
         "properties": {"highway": "crossing"}},                            # a node of a tagged way: skipped
    ])
    point, area = X.facilities("schools")
    assert point == {"name": "مدرسة", "name_en": "School", "type": "schools", "subtype": "school",
                     "lat": 31.1, "lon": 35.1, "osm_id": "node/1"}
    assert area["osm_id"] == "way/2" and area["bounds"] == [31.0, 35.0, 31.2, 35.2]
    assert (round(area["lat"], 6), round(area["lon"], 6)) == (31.1, 35.1)   # centre of the box, as Overpass


def test_roads_keep_only_our_classes(monkeypatch):
    line = {"type": "LineString", "coordinates": [[35.0, 31.0], [35.1, 31.1]]}
    fake(monkeypatch, [
        {"id": "w1", "geometry": line, "properties": {"highway": "primary", "name": "شارع", "name:en": "St"}},
        {"id": "w2", "geometry": line, "properties": {"highway": "footway"}},
        {"id": "n3", "geometry": {"type": "Point", "coordinates": [35.0, 31.0]},
         "properties": {"highway": "traffic_signals"}},
    ])
    assert X.roads() == [{"osm_id": "way/1", "highway": "primary", "name": "شارع", "name_en": "St",
                          "geometry": line}]


def test_outlines_keep_local_named_areas(monkeypatch):
    square = [[[[35.0, 31.0], [35.1, 31.0], [35.1, 31.1], [35.0, 31.0]]]]
    area = {"type": "MultiPolygon", "coordinates": square}
    fake(monkeypatch, [
        {"id": "a21", "geometry": area, "properties": {"boundary": "administrative", "admin_level": "8",
                                                       "name": "عزون"}},        # relation 10
        {"id": "a40", "geometry": area, "properties": {"place": "village", "name": "عقابا"}},   # way 20
        {"id": "a43", "geometry": area, "properties": {"boundary": "administrative", "admin_level": "4",
                                                       "name": "محافظة"}},      # too big a level
        {"id": "a44", "geometry": area, "properties": {"landuse": "residential"}},   # no name
        {"id": "w9", "geometry": {"type": "LineString", "coordinates": []}, "properties": {"name": "x"}},
    ])
    found = X.outlines()
    assert [(o["osm_id"], o["kind"]) for o in found] == [("relation/10", "admin_level 8"),
                                                         ("way/20", "place=village")]
