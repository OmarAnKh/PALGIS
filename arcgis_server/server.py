"""ArcGIS REST MCP server (small, read-only) for the official GeoMOLG layers of the Ministry of Local Government.

Why custom: we found no well-established open-source ArcGIS REST MCP server to install, so this small server
offers the two things the agent asks GeoMOLG for at a point. The real work is in arcgis_server/geomolg.py
(also used by the agent for whole areas); the layers are the rows of arcgis_server/layers.csv.

Access needs GEOMOLG_USERNAME + GEOMOLG_PASSWORD (or a ready GEOMOLG_TOKEN) in .env. Without it, or if GeoMOLG does not answer, the tools return
status "not_available" and the rest of the app keeps working.
"""
from mcp.server.fastmcp import FastMCP

from arcgis_server import geomolg

mcp = FastMCP("arcgis", log_level="WARNING")


@mcp.tool()
def list_geomolg_layers() -> dict:
    """List the official GeoMOLG layers (Ministry of Local Government) this system can read, what each one
    answers, and whether access is configured. Example: «ما طبقات وزارة الحكم المحلي المتوفرة؟»"""
    return geomolg.list_layers()


@mcp.tool()
def geomolg_at_point(lat: float, lon: float, layers: list[str] | None = None) -> dict:
    """Official GeoMOLG data at a point: master-plan zone and its building rules, Area A/B/C, agricultural
    land value, nature reserve, land cover. layers: keys from list_geomolg_layers (empty = all).
    Example: «ما تصنيف الأرض عند هذه النقطة؟» -> geomolg_at_point(31.90, 35.20)"""
    return geomolg.at_point(lat, lon, layers)


if __name__ == "__main__":
    mcp.run()
