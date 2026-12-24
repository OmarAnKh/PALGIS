"""Conversation state for one user: study area, language, last distances, results, tool log.
The API (backend/main.py) keeps one Session per browser; the CLI keeps one per run.

Geometries are GeoJSON dicts in lon/lat (EPSG:4326); geo/helpers.py measures them with PostGIS.
Everything in `view` is language-neutral data (keys, numbers, names in both languages);
the frontend turns it into Arabic or English labels."""
import re
from dataclasses import dataclass, field

from agent.tool_log import ToolLog
from geo import helpers

LANGUAGES = ("ar", "en")


def detect_language(text: str, default: str = "en") -> str:
    """The language a text is written in: 'ar' if it has Arabic letters, 'en' if it has Latin
    letters, otherwise `default` (e.g. a question that is only numbers)."""
    if re.search(r"[؀-ۿ]", text or ""):
        return "ar"
    return "en" if re.search(r"[A-Za-z]", text or "") else default


@dataclass
class Session:
    study_area: dict | None = None   # see set_locality / set_point / set_polygon
    language: str = "ar"             # reply language: "ar" or "en"
    default_radius_m: int = 500      # radius used for a clicked point
    last_distance: dict = field(default_factory=dict)   # facility type -> metres
    last_gap_type: str | None = None
    history: list = field(default_factory=list)          # [(question, answer), ...]
    view: dict = field(default_factory=dict)             # map layers, table, chart, stats, citations
    route_points: dict = field(default_factory=dict)     # {"start": (lat, lon), "end": (lat, lon)} set on the map
    report: dict | None = None
    site_points: dict = field(default_factory=dict)      # {site id: all scored site-finder points} (re-ranking)
    log: ToolLog = field(default_factory=ToolLog)

    # ---------------------------------------------------------- study area setters
    # Each study area keeps: geometry (GeoJSON), a centre point (lat, lon), its bounding box
    # (min_lat, min_lon, max_lat, max_lon) for the map, and a name in Arabic and English.
    def set_locality(self, match: dict, boundary: dict) -> None:
        self.study_area = {"kind": "locality", "name": match["name_ar"], "name_en": match.get("name_en", ""),
                           "locality": match, "geometry": boundary["geometry"], "source": boundary["source"],
                           "approximate": boundary["approximate"],
                           "point": (float(match["lat"]), float(match["lon"])), "radius_m": None,
                           "bbox": helpers.bbox(boundary["geometry"])}

    def set_point(self, lat: float, lon: float, radius_m: int | None = None) -> None:
        r = radius_m or self.default_radius_m
        geom = helpers.circle(lat, lon, r)
        self.study_area = {"kind": "point", "name": f"نقطة ({lat:.5f}، {lon:.5f})",
                           "name_en": f"Point ({lat:.5f}, {lon:.5f})", "locality": None,
                           "geometry": geom, "source": "click", "approximate": False,
                           "point": (lat, lon), "radius_m": r, "bbox": helpers.bbox(geom)}

    def set_polygon(self, geom: dict) -> None:
        self.study_area = {"kind": "polygon", "name": "المنطقة المرسومة", "name_en": "Drawn area",
                           "locality": None, "geometry": geom, "source": "drawn", "approximate": False,
                           "point": helpers.centroid(geom), "radius_m": None, "bbox": helpers.bbox(geom)}

    def area_name(self) -> str:
        """Name of the study area in the reply language."""
        a = self.study_area or {}
        return (a.get("name_en") or a.get("name", "")) if self.language == "en" else a.get("name", "")

    def describe_area(self) -> str:
        """One line about the study area (and route points), added to every question sent to the model."""
        return self._describe_study_area() + self._describe_route_points()

    def _describe_route_points(self) -> str:
        names = {"start": "start point A", "end": "end point B"}
        parts = [f"{names[k]} lat={p[0]:.5f}, lon={p[1]:.5f}" for k, p in self.route_points.items() if p]
        return f" Route points set on the map: {'; '.join(parts)}." if parts else ""

    def _describe_study_area(self) -> str:
        a = self.study_area
        if not a:
            return "Current study area: none selected yet."
        if a["kind"] == "locality":
            approx = " (APPROXIMATE circle boundary)" if a["approximate"] else ""
            return (f"Current study area: locality {a['name']} / {a['name_en']} (PCBS code "
                    f"{a['locality']['pcbs_code']}, governorate {a['locality']['governorate']}){approx}.")
        if a["kind"] == "point":
            return (f"Current study area: a clicked point lat={a['point'][0]:.5f}, lon={a['point'][1]:.5f} "
                    f"with radius {a['radius_m']} m. PCBS figures exist only for whole localities.")
        return (f"Current study area: a polygon drawn by the user "
                f"({helpers.area_dunams(a['geometry'])} dunams). PCBS figures exist only for whole localities.")

    def area_geojson(self) -> dict | None:
        return self.study_area["geometry"] if self.study_area else None

    def clear(self) -> None:
        self.__init__(default_radius_m=self.default_radius_m, language=self.language)


def point_geojson(lat: float, lon: float) -> dict:
    return {"type": "Point", "coordinates": [lon, lat]}
