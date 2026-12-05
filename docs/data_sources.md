# Data sources

| Source | What we use | Licence / terms | Date | Known limitations |
|---|---|---|---|---|
| OpenStreetMap (via `osm-mcp-server`, Overpass, Nominatim) | schools, health facilities, pharmacies, parks/playgrounds; locality polygons | ODbL – credit "© OpenStreetMap contributors" (shown on map and report) | live; cached up to 7 days | may be incomplete; always called "mapped facilities"; some localities have no polygon (approximate 2 km circle used and labelled) |
| PCBS – population projections | mid-year population per locality 2017–2021 (Ramallah 301810, Al-Bireh 301790); PCBS publishes no locality table after 2021 | cite PCBS with link | "Projected Mid-Year Population for Ramallah & Al-Bireh Governorate by Locality 2017-2021" (<https://www.pcbs.gov.ps/Portals/_Rainbow/Documents/RamallhE.html>, downloaded 2026-12-04) | locality level; latest year 2021 |
| PCBS – Census 2017 | population total and age groups 5–9, 10–14 for Ramallah & Al-Bireh **governorate** (322,193; 37,484; 34,719) | cite PCBS with link | Final Results – Detailed Report, Ramallah and Al-Bireh Governorate (Aug 2019), Table 1 p. 43 and Table 3 p. 49 (<https://www.pcbs.gov.ps/Downloads/book2460.pdf>) | **governorate level only**; housing (apartments) not loaded |
| PCBS – education statistics | basic-stage students in the governorate's schools, all supervising authorities: 76,950 (2023/24), 78,357 (2024/25) | cite PCBS with link | Distribution of Basic Stage Students … 2011/2012-2024/2025, disseminated 01/09/2025 (<https://pcbs.gov.ps/Portals/_Rainbow/Documents/Basic_Students_en.html>) | **governorate level only** |
| OpenStreetMap – buildings and roads | building footprints (closed ways `building=*`) and roads (`highway` = motorway … service) via Overpass, cached in PostGIS | ODbL, © OpenStreetMap contributors | downloaded 2026-12-04 (`scripts.load_osm`) | mapped features only; may be incomplete; building relations left out |
| Road network for routes (derived) | the saved roads cut into pieces at every point (`road_edges`, `road_nodes`); pgRouting `pgr_dijkstra` finds the fastest driving route | ODbL, © OpenStreetMap contributors | built from the roads download on first use | ESTIMATED time from our typical speeds per road class (`geo/routing.SPEED_KMH`): no traffic, lights or checkpoints; one-way streets not considered; car roads only |
| Ramallah Municipality – building-permit leaflet | «نشرة تعريفية: شروط تراخيص البناء في بلدية رام الله», 18 pages, indexed for search_documents | cite title and page | no printed year (PDF made 2014) | Ramallah's 1999 master-plan regulations have no PDF online; the nursery regulation PDF is scanned (not indexed) |
| GeoMOLG (optional) | master-plan land use at a point | [confirm terms] | [fill in] | public access unconfirmed; disabled while `GEOMOLG_LANDUSE_URL` is empty |
| Rules and instructions PDFs | passages for document answers | published documents; cite title and page | see below | scanned pages not indexed (no OCR); answers are guidance only |

> All PCBS rows are now official (downloaded 2026-12-04). If SAMPLE rows are ever added again, label them
> `source_title` = "SAMPLE — replace with official PCBS figures"; the app then shows a warning.

## Indexed documents

Fill one row per PDF (same information as `docs_server/documents/catalogue.csv`):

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

Full download links are in `docs_server/documents/catalogue.csv` (`source_url`).
