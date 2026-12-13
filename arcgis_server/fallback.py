"""Offline fallback for GeoMOLG, read from a local snapshot in PostGIS.

The live GeoMOLG service (arcgis_server/geomolg.py) closes to the public in the mornings. When it cannot be
reached, the agent still answers MASTER-PLAN questions from a local copy of the "approved urban master plans"
layer, loaded once from a GeoPackage by scripts/load_master_plan.py into the `master_plan` table.

Only the master-plan land-use layer ("landuse") has a local snapshot; the other GeoMOLG layers (Areas A/B/C,
reserves, …) have no offline copy. The point fallback gives the zone name but NOT the per-zone building rules
(floors, setbacks): those come only from the live service. Geometry stays in PostGIS and is measured later by
geo/helpers.summarise_layer, exactly like the live GeoMOLG data.

geomolg.py calls these functions only AFTER a live call has failed, so the normal online path is unchanged.
"""
import json

from arcgis_server import geomolg

# Shown as the source so the answer makes clear it is the saved copy, not the live service.
SNAPSHOT_SOURCE = ("نسخة محلية محفوظة من المخططات الهيكلية (خدمة جيومولج مغلقة حالياً) / "
                   "local master-plan snapshot (the live GeoMOLG service is unavailable right now)")


def have_master_plan() -> bool:
    """True if the master-plan snapshot has been loaded (scripts/load_master_plan.py)."""
    try:
        from geo import db
        return db.one("SELECT 1 FROM master_plan LIMIT 1") is not None
    except Exception:
        return False


def landuse_in_box(bbox: tuple) -> dict | None:
    """Master-plan zones touching bbox = (min_lat, min_lon, max_lat, max_lon), shaped exactly like
    geomolg.features_in_box('landuse', ...). None if there is no local snapshot."""
    if not have_master_plan():
        return None
    try:
        from geo import db
        found = db.query(
            "SELECT ST_AsGeoJSON(geom) AS gj, landuse, community FROM master_plan "
            "WHERE geom && ST_MakeEnvelope(%(w)s, %(s)s, %(e)s, %(n)s, 4326) "
            "LIMIT %(lim)s",
            {"w": bbox[1], "s": bbox[0], "e": bbox[3], "n": bbox[2], "lim": geomolg.MAX_FEATURES})
    except Exception:
        return None
    features = [{"type": "Feature", "geometry": json.loads(r["gj"]),
                 "properties": {"category": r["landuse"], "category_en": None, "name": r["community"]}}
                for r in found if r["gj"]]
    return {"status": "ok", "layer": geomolg.layer_info("landuse"), "features": features,
            "count": len(features), "truncated": len(features) >= geomolg.MAX_FEATURES,
            "source": SNAPSHOT_SOURCE}


def landuse_at_point(lat: float, lon: float) -> dict | None:
    """The master-plan zone(s) at a point, shaped like geomolg.at_point but for the landuse layer only and
    WITHOUT the building rules (only the live service has those). None if there is no local snapshot."""
    if not have_master_plan():
        return None
    try:
        from geo import db
        found = db.query(
            "SELECT DISTINCT landuse, community FROM master_plan "
            "WHERE ST_Intersects(geom, ST_SetSRID(ST_Point(%(lon)s, %(lat)s), 4326)) LIMIT 3",
            {"lon": lon, "lat": lat})
    except Exception:
        return None
    info = geomolg.layer_info("landuse")
    features = [{"LandUse Arabic": r["landuse"], "CommunityName Arabic": r["community"]} for r in found]
    return {"status": "ok", "lat": lat, "lon": lon, "note": SNAPSHOT_SOURCE,
            "source_title": geomolg.SOURCE_TITLE, "source_url": geomolg.SOURCE_URL,
            "layers": [{"layer": "landuse", "name_ar": info["name_ar"], "name_en": info["name_en"],
                        "coverage": info["coverage"], "found": bool(features), "features": features}]}
