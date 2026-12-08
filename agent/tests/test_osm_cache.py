"""Getting OSM facilities: the OSM MCP server first, our Overpass helper for areas (and for points
when the MCP server fails), saved in PostGIS and reused for any area inside a saved download.
OSM and Overpass are faked: no internet needed. The test boxes are in the sea west of Gaza, so they
never mix with real saved data."""
import asyncio
from types import SimpleNamespace

import pytest
import requests

from agent import osm_data
from agent.mcp_hub import ServerUnavailable
from geo import db, palestine

BBOX = (32.500, 33.500, 32.510, 33.510)        # min_lat, min_lon, max_lat, max_lon
INSIDE = (32.503, 33.503, 32.507, 33.507)      # a smaller box inside BBOX
PARTLY = (32.505, 33.505, 32.520, 33.520)      # only partly inside BBOX
HUB = SimpleNamespace(status={"osm": "ok"})


@pytest.fixture(autouse=True)
def no_clipping(monkeypatch):
    """The test boxes are in the sea, outside Palestine: don't clip them away (tested in geo/tests)."""
    monkeypatch.setattr(palestine, "clip_download", lambda kind, key: 0)


def mcp_points(facility_type):
    return [{"name": "صيدلية النور", "name_en": "Al-Nour", "type": facility_type, "subtype": "pharmacy",
             "lat": 32.5051, "lon": 33.5052, "osm_id": "node/1"},
            {"name": "صيدلية النور", "name_en": "", "type": facility_type, "subtype": "pharmacy",
             "lat": 32.5052, "lon": 33.5052, "osm_id": "node/2"}]   # same name 11 m away: a duplicate


def overpass_answer(facility_type, bbox):
    return [{"name": "", "name_en": "", "type": facility_type, "subtype": "pharmacy", "lat": 32.5080,
             "lon": 33.5080, "osm_id": "way/3", "bounds": [32.5078, 33.5078, 32.5082, 33.5082]},
            {"name": "صيدلية القدس", "name_en": "", "type": facility_type, "subtype": "pharmacy",
             "lat": 32.5030, "lon": 33.5030, "osm_id": "node/4"}]


async def broken_mcp(hub, facility_type, bbox):
    raise ServerUnavailable("osm.search_category error: 406")


def broken_overpass(facility_type, bbox):
    raise requests.RequestException("All Overpass servers failed")


@pytest.fixture()
def clean(postgis):
    """Remove the test downloads before and after each test."""
    sql = "DELETE FROM osm_fetch WHERE facility_type = 'pharmacies' AND ST_Intersects(bbox, ST_MakeEnvelope(33.4, 32.4, 33.6, 32.6, 4326))"
    db.query(sql)
    yield
    db.query(sql)


def test_mcp_points_plus_overpass_areas_saved_and_read_back(clean, monkeypatch):
    calls = []

    async def fake_mcp(hub, facility_type, bbox):
        calls.append(facility_type)
        return mcp_points(facility_type)

    monkeypatch.setattr(osm_data, "_nodes_from_mcp", fake_mcp)
    monkeypatch.setattr(osm_data, "fetch_facilities", overpass_answer)
    first, source = asyncio.run(osm_data.get_facilities(HUB, "pharmacies", BBOX))
    again, source_again = asyncio.run(osm_data.get_facilities(HUB, "pharmacies", BBOX))
    # MCP points (duplicate removed) + the Overpass AREA; the Overpass point is not used (MCP worked)
    assert sorted(f["osm_id"] for f in first) == ["node/1", "way/3"] and source == "OSM MCP server + Overpass areas"
    assert again == first and source_again.startswith("PostGIS (downloaded") and calls == ["pharmacies"]
    assert next(f for f in again if f["osm_id"] == "way/3")["bounds"] == [32.5078, 33.5078, 32.5082, 33.5082]


def test_area_inside_a_saved_download_comes_from_postgis(clean, monkeypatch):
    monkeypatch.setattr(osm_data, "fetch_facilities", overpass_answer)
    assert osm_data.preload("pharmacies", BBOX) == 2              # like scripts/load_osm.py
    monkeypatch.setattr(osm_data, "_nodes_from_mcp", broken_mcp)   # must not be needed
    monkeypatch.setattr(osm_data, "fetch_facilities", broken_overpass)
    facilities, source = asyncio.run(osm_data.get_facilities(HUB, "pharmacies", INSIDE))
    assert [f["osm_id"] for f in facilities] == ["node/4"]         # only the one inside the small box
    assert source.startswith("PostGIS (downloaded")


def test_points_come_from_overpass_when_the_mcp_server_fails(clean, monkeypatch):
    monkeypatch.setattr(osm_data, "_nodes_from_mcp", broken_mcp)
    monkeypatch.setattr(osm_data, "fetch_facilities", overpass_answer)
    facilities, source = asyncio.run(osm_data.get_facilities(HUB, "pharmacies", BBOX))
    assert sorted(f["osm_id"] for f in facilities) == ["node/4", "way/3"]
    assert source == "Overpass helper (the OSM MCP server failed)"


def test_old_saved_data_is_used_when_osm_is_unreachable(clean, monkeypatch):
    monkeypatch.setattr(osm_data, "fetch_facilities", overpass_answer)
    osm_data.preload("pharmacies", BBOX)
    db.query("UPDATE osm_fetch SET fetched_at = now() - interval '30 days' WHERE fetch_key = %(k)s",
             {"k": osm_data._bbox_key("pharmacies", BBOX)})                # older than 7 days
    monkeypatch.setattr(osm_data, "_nodes_from_mcp", broken_mcp)
    monkeypatch.setattr(osm_data, "fetch_facilities", broken_overpass)
    facilities, source = asyncio.run(osm_data.get_facilities(HUB, "pharmacies", INSIDE))
    assert len(facilities) == 1 and "OpenStreetMap unreachable" in source
    # a box only PARTLY covered by saved data is never answered from it (the count would be wrong)
    with pytest.raises(ServerUnavailable):
        asyncio.run(osm_data.get_facilities(HUB, "pharmacies", PARTLY))


def test_osm_switched_off_gives_unavailable(monkeypatch):
    # OSM switched off on purpose (test question 20): no fallback, a clear "unavailable"
    with pytest.raises(ServerUnavailable):
        asyncio.run(osm_data.get_facilities(SimpleNamespace(status={"osm": "disabled"}), "pharmacies", BBOX))
