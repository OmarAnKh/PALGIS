"""ArcGIS REST MCP server (small, read-only) for the GeoMOLG land-use layer.

Why custom: we found no well-established open-source ArcGIS REST MCP server to install,
so this ~80-line server does the two things we need: describe the layer and query it at a point.

The layer URL comes from GEOMOLG_LANDUSE_URL (set in mcp_servers.json), for example
  https://<server>/arcgis/rest/services/<folder>/<service>/MapServer/0
If it is empty or the service does not answer, every tool returns status "not_available"
and the rest of the app keeps working.
"""
import os

import requests
from mcp.server.fastmcp import FastMCP

URL = os.getenv("GEOMOLG_LANDUSE_URL", "").rstrip("/")
HEADERS = {"User-Agent": "PalGIS-Assistant/1.0 (student project)"}
mcp = FastMCP("arcgis", log_level="WARNING")

NOT_AVAILABLE = {"status": "not_available",
                 "reason": "طبقة استعمالات الأراضي غير متاحة في المشروع التجريبي / "
                           "The land-use layer is not available in the pilot"}


def _get(path: str, params: dict) -> dict:
    r = requests.get(f"{URL}{path}", params={**params, "f": "json"}, headers=HEADERS, timeout=20)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise RuntimeError(data["error"].get("message", "ArcGIS error"))
    return data


@mcp.tool()
def describe_landuse_layer() -> dict:
    """Describe the GeoMOLG master-plan land-use layer (name, fields).
    Returns status 'not_available' if the layer is not configured or not reachable."""
    if not URL:
        return NOT_AVAILABLE
    try:
        info = _get("", {})
        return {"status": "ok", "name": info.get("name"), "geometry_type": info.get("geometryType"),
                "fields": [f["name"] for f in info.get("fields", [])], "url": URL}
    except Exception as e:
        return {**NOT_AVAILABLE, "error": str(e)[:200]}


@mcp.tool()
def landuse_at_point(lat: float, lon: float) -> dict:
    """Planned land use (master-plan designation) at a point, from GeoMOLG.
    Example: «ما استعمال الأرض عند هذه النقطة؟» -> landuse_at_point(31.90, 35.20)"""
    if not URL:
        return NOT_AVAILABLE
    try:
        data = _get("/query", {"geometry": f"{lon},{lat}", "geometryType": "esriGeometryPoint",
                               "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
                               "outFields": "*", "returnGeometry": "false"})
    except Exception as e:
        return {**NOT_AVAILABLE, "error": str(e)[:200]}
    features = [f.get("attributes", {}) for f in data.get("features", [])]
    if not features:
        return {"status": "ok", "features": [], "note": "No land-use polygon at this point"}
    return {"status": "ok", "features": features[:3], "source_title": "GeoMOLG", "source_url": URL}


if __name__ == "__main__":
    mcp.run()
