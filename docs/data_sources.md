# Data sources

Where every dataset comes from, its licence and its limits. Credit line used on the map and in reports:
**© OpenStreetMap contributors (ODbL) · Palestinian Central Bureau of Statistics (PCBS) · Ministry of Local Government**.
OpenStreetMap data is under the [Open Database Licence](https://www.openstreetmap.org/copyright): anything derived
from it (our saved tables, the routing network, the database seed) must keep the credit and stays under the ODbL.

| Source | What we use | Licence / terms | Date | Known limitations |
|---|---|---|---|---|
| OpenStreetMap (Geofabrik extract for the saved national data; `osm-mcp-server`, Overpass, Nominatim on demand) | schools, health facilities, pharmacies, parks/playgrounds for all of Palestine (clipped to the West Bank / Gaza outline); locality polygons; locality centre points (`place=*`, matched by `scripts/prepare_localities.py`) | ODbL – credit "© OpenStreetMap contributors" (shown on map and report) | live; cached up to 7 days | may be incomplete; always called "mapped facilities"; in Gaza many places are retagged as ruins / brownfield and may not show the current situation; some localities have no polygon (approximate 2 km circle used and labelled) |
| PCBS – population projections | mid-year population per locality 2017–2026 for all 16 governorates (531 codes; 463 with a map point) | cite PCBS with link | "Projected Mid-Year Population for <Governorate> by Locality 2017-2026" (published 30-05-2021), <https://microdata.pcbs.gov.ps/statisticsIndicatorsTables.aspx?lang=en&table_id=695> … 711 (Arabic names from `lang=ar`), downloaded 2026-12-07 by `scripts/prepare_localities.py` | projections, not counts; Gaza figures are pre-war; East Jerusalem (J1) not in these tables |
| PCBS – Census 2017 | population total and age groups 5–9, 10–14 for Ramallah & Al-Bireh **governorate** only (other governorates not loaded) (322,193; 37,484; 34,719) | cite PCBS with link | Final Results – Detailed Report, Ramallah and Al-Bireh Governorate (Aug 2019), Table 1 p. 43 and Table 3 p. 49 (<https://www.pcbs.gov.ps/Downloads/book2460.pdf>) | **governorate level only**; housing (apartments) not loaded |
| PCBS – education statistics | basic-stage students per governorate (all supervising authorities), 2022/23–2024/25, 16 governorates (Gaza only where published) | cite PCBS with link | Distribution of Basic Stage Students … 2011/2012-2024/2025, disseminated 01/09/2025 (<https://pcbs.gov.ps/Portals/_Rainbow/Documents/Basic_Students_en.html>) | **governorate level only** |
| Palestine outline (derived from OpenStreetMap) | 16 governorate polygons (OSM admin relations); West Bank and Gaza = their union (`geo/data/palestine_regions.geojson`, `regions` table) | ODbL, © OpenStreetMap contributors | 2026-12-07 | the Jerusalem governorate polygon leaves out East Jerusalem (J1) |
| OpenStreetMap – buildings and roads | roads (`highway` = motorway … service) for all of Palestine and building footprints (closed ways `building=*`) for Ramallah & Al-Bireh (elsewhere on demand via Overpass), cached in PostGIS | ODbL, © OpenStreetMap contributors | Geofabrik extract "Israel and Palestine" of 2026-12-07 (<https://download.geofabrik.de/asia/israel-and-palestine.html>), loaded 2026-12-08 by `scripts.load_osm` | mapped features only; may be incomplete; building relations left out |
| Road network for routes (derived) | the saved roads cut into pieces at every point (`road_edges`, `road_nodes`); pgRouting `pgr_dijkstra` finds the fastest driving route | ODbL, © OpenStreetMap contributors | built by `scripts.load_osm` or in the background when the app starts | ESTIMATED time from our typical speeds per road class (`geo/routing.SPEED_KMH`): no traffic, lights, checkpoints or closures; one-way streets not considered; car roads only; Gaza and the West Bank are not connected |
| Ramallah Municipality – building-permit leaflet | «نشرة تعريفية: شروط تراخيص البناء في بلدية رام الله», 18 pages, indexed for search_documents | cite title and page | no printed year (PDF made 2014) | Ramallah's 1999 master-plan regulations have no PDF online; the nursery regulation PDF is scanned (not indexed) |
| GeoMOLG – Ministry of Local Government (<https://geomolg.ps>) | official layers OSM does not have (`arcgis_server/layers.csv`): approved master-plan land use with each zone's building rules, Areas A/B/C, agricultural land value, nature reserves, land cover, archaeological sites; MoLG building footprints (used only when OSM has none) | terms of use to be confirmed with MoLG; cite "Ministry of Local Government – GeoMOLG" | live (ArcGIS Server 10.71), downloads kept in memory for a day | every service needs an access token: a GeoMOLG account (`GEOMOLG_USERNAME` / `GEOMOLG_PASSWORD`), a ready `GEOMOLG_TOKEN`, or the open viewer's public token (the portal's own — note it in a demo); only with none of these (and `GEOMOLG_PUBLIC=0`) does the app say GeoMOLG is not available. The public service closes most mornings (land use then from the offline snapshot below). West Bank only; field names taken from the public viewer configuration; parcels, checkpoints and settlement layers exist but are out of scope |
| GeoMOLG master-plan – offline snapshot (`master_plan` table) | a local copy of the approved master-plan **land-use** layer (`cache/master_plan.gpkg`, EPSG:28191, 57,118 zones), loaded by `scripts/load_master_plan.py`; used only when the live service is unavailable | same GeoMOLG terms as above; cite "Ministry of Local Government – GeoMOLG (local snapshot)" | GeoPackage obtained from the team (git-ignored, not in the seed) | land-use layer only; at a point it gives the zone but not its building rules (only the live service has those); file provenance/vintage to confirm with the team |
| Rules and instructions PDFs | passages for document answers | published documents; cite title and page | see below | scanned pages not indexed (no OCR); answers are guidance only |

> All PCBS rows are now official (downloaded 2026-12-04). If SAMPLE rows are ever added again, label them
> `source_title` = "SAMPLE — replace with official PCBS figures"; the app then shows a warning.

## Indexed documents

Downloaded and catalogued by `python -m scripts.download_documents` from the Ministry of Local Government
regulations page <https://www.molg.pna.ps/ar/categories/73/> (downloaded 2026-12-03). All pages contain text
(no scanned pages).

| doc_id | Title | Issuer | Year | Type | Scope | Pages | Used for |
|---|---|---|---|---|---|---|---|
| MOLG-BLD-2011 | نظام الأبنية والتنظيم للهيئات المحلية رقم (6) لسنة 2011 | مجلس الوزراء | 2011 | regulation | national | 37 | D1–D5 (setbacks, building ratios, licence documents, uses, floors) |
| MOLG-BLD-2011-AMD-2020 | قرار مجلس الوزراء رقم (15) لسنة 2020 بتعديل نظام الأبنية والتنظيم للهيئات المحلية | مجلس الوزراء | 2020 | regulation | national | 5 | amendment (licensing requirements) |
| MOLG-OUTSIDE-2016 | نظام الأبنية والتنظيم للأراضي خارج حدود المخططات الهيكلية رقم (1) لسنة 2016 | مجلس الوزراء | 2016 | regulation | national | 17 | land outside master plans |
| MOLG-OUTSIDE-2016-AMD-2018 | قرار مجلس الوزراء رقم (3) لسنة 2018 بتعديل نظام الأبنية والتنظيم للأراضي خارج حدود المخططات الهيكلية | مجلس الوزراء | 2018 | regulation | national | 2 | amendment |
| MOLG-PARKING-2017 | نظام مواقف المركبات في مناطق الهيئات المحلية رقم (3) لسنة 2017 | وزير الحكم المحلي | 2017 | regulation | national | 6 | parking requirements |
| RAM-PERMIT-LEAFLET | نشرة تعريفية: شروط تراخيص البناء في بلدية رام الله | بلدية رام الله | – | guideline | Ramallah | 18 | building-permit requirements in Ramallah |

Full download links are in `docs_server/documents/catalogue.csv` (`source_url`).
