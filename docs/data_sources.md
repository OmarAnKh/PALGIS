# Data sources

| Source | What we use | Licence / terms | Date | Known limitations |
|---|---|---|---|---|
| OpenStreetMap (via `osm-mcp-server`, Overpass, Nominatim) | schools, health facilities, pharmacies, parks/playgrounds; locality polygons | ODbL – credit "© OpenStreetMap contributors" (shown on map and report) | live; cached up to 7 days | may be incomplete; always called "mapped facilities"; some localities have no polygon (approximate 2 km circle used and labelled) |
| PCBS – population projections | population 2017 (census) and 2018–2026 (projections) per locality | cite PCBS with link | [fill in table title and publication date] | locality level only |
| PCBS – Census 2017 | age 5–9, 10–14, total population, occupied housing units, apartments | cite PCBS with link | 2017 | locality level only |
| PCBS – education statistics | basic-stage students by governorate, 2024/2025 | cite PCBS with link | [fill in] | **governorate level only** |
| GeoMOLG (optional) | master-plan land use at a point | [confirm terms] | [fill in] | public access unconfirmed; disabled while `GEOMOLG_LANDUSE_URL` is empty |
| Rules and instructions PDFs | passages for document answers | published documents; cite title and page | see below | scanned pages not indexed (no OCR); answers are guidance only |

> ⚠️ The repository currently contains **SAMPLE** PCBS rows (`source_title` = "SAMPLE — replace with
> official PCBS figures"). They are not real figures. Replace them before any real use.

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
