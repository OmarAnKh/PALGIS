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
| GeoMOLG (optional) | master-plan land use at a point | terms not confirmed (not used) | – | public access unconfirmed; disabled while `GEOMOLG_LANDUSE_URL` is empty |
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


# PalGIS Assistant – Developer guide

For the team and anyone changing the code. Install first: [setup_guide.md](setup_guide.md).
How the parts fit together: [system_design.md](system_design.md). Exact names and values: [reference.md](reference.md).

## 1. Repository layout

```
agent/          the agent, our 10 analysis tools, saved results, tool log + reasons, MCP hub   (Student A)
geo/            PostGIS helpers, routing, Palestine outline, OSM downloads, database tables     (Student A)
arcgis_server/  MCP server: GeoMOLG land use (off)                                             (Student A)
pcbs_server/    MCP server: PCBS statistics + the CSV files                                     (Student B)
docs_server/    MCP server: PDF indexing and hybrid search + the PDFs                           (Student B)
backend/        FastAPI app, sessions, reports                                                 (Student C)
frontend/       React + TypeScript web app                                                     (Student C)
scripts/        start, data loading, checks, evaluation
db/             database image (PostGIS + pgRouting) and seed data
tests/          evaluation questions and results (unit tests live next to each package)
docs/           this documentation
```

**Web app** (`frontend/src/`)

| File | What it does |
|---|---|
| `app/` (`TopBar.tsx`, `useConversation.ts`, …) | Page layout, language switch, conversation state (asks, recompute, errors) |
| `api/index.ts` | All calls to the backend (`/api/...`) with the session id |
| `components/Chat.tsx` | Messages, sources, the steps table with "Why?", ⚡ saved result + Recompute |
| `components/MapView.tsx` | Leaflet map: layers, legend, click a point, drawing tools, route button |
| `components/Sidebar.tsx` | Study area panel: locality search, radius, facility types, Report and Clear buttons |
| `components/DataPanel.tsx` | Table, chart and CSV download |
| `components/ReportPage.tsx`, `DocumentsPage.tsx` | Report page (print, rewrite with AI) and the indexed documents list |
| `features/` | Study-area chip, status indicator, offline / sample / data notices, error boundary |
| `i18n/ar.ts`, `i18n/en.ts`, `names.ts` | Every interface text in both languages; Arabic / English names of data keys |
| `types.ts`, `index.css` | Shared types; colours and fonts |

## 2. Rules every change must keep

These come from the project brief (full list in `CLAUDE.md`).

1. **Simple code.** Short functions, comments, no clever abstractions: every file must be explainable in a demo.
2. **The model never computes numbers.** Distances, areas, rates and percentages come from tools / SQL only.
3. **Measure in EPSG:32636, display in EPSG:4326.** Keep geometry in SQL (PostGIS); no Shapely / GeoPandas.
4. **Never present sample data as real PCBS data.**
5. **Rules answers only from retrieved passages**, with title, page and article. Never invent them.
6. **OSM = "mapped facilities"**: "not found" does not mean "does not exist".
7. **Ask before adding layers or features**; keep out-of-scope items out (parcels, walking routes, accounts, …).
8. **No secrets in code.** `GROQ_API_KEY` only in `.env`.
9. **The app keeps running** if OSM, ArcGIS or Groq fails: a clear message in the user's language, never a crash.
10. **Two languages everywhere**: every UI text in `frontend/src/i18n/ar.ts` and `en.ts`; every fixed backend
    message in both languages; data sent to the app is language-neutral (keys + `name` / `name_en`).

Style: code, comments and docstrings in English; MCP tool docstrings in English with one Arabic example.
Frontend: Tailwind classes with logical sides (`ms-`, `pe-`, `start-`); colours and fonts only in `src/index.css`.

## 3. Everyday workflow

```bash
docker compose up -d --build                 # app + database
# ... change code (the project folder is mounted into the container; restart the app for Python changes)
docker compose restart app
docker compose run --rm app pytest           # must stay green
cd frontend && npm run build && npm run lint # after frontend changes (type check + lint)
docker compose run --rm app python -m scripts.run_eval   # after changing prompts or tools
```

Commit with your own name. Never commit `.env`, `cache/` or `frontend/dist/`.

## 4. Tests

- **Unit tests** (104): `pytest` from the project root. They are offline: a fake LLM, fake OSM data and
  `EMBED_MODEL=fake`. Tests that need geometry take the `postgis` fixture (`conftest.py`) and are skipped if the
  database is not running. `conftest.py` sets `SAVED_RESULTS=0`; cache tests switch it on themselves.
- **Evaluation**: `scripts/run_eval.py` asks the 45 questions in `tests/test_questions.csv` with the real model
  and writes `tests/results.csv` (tools called, answer, time, whether the expected tool was used).
  Target: expected tool used in ≥ 85% (39/45); current 42/45. It empties the answer cache first so every question is
  really worked out (except the `cache` category, which tests saved answers). One run uses a large part of the Groq
  free daily quota: run it once, not in parallel with other work.
- **Numbers**: fill `qgis_expected` in `tests/test_questions.csv` from QGIS (same area, measured in EPSG:32636) and
  compare with `results.csv`.

## 5. How to …

### Add an analysis tool
1. Write the geometry as SQL in `geo/helpers.py` (or `geo/routing.py`), returning GeoJSON dicts and plain numbers.
2. Add an `@tool` function in `agent/tools.py` → `build_local_tools`. Short docstring in English + one Arabic example.
   Log each step with `log(...)`; put map layers / table / chart in `S.view`; return a short JSON summary.
3. Add the step name to `agent/tool_reasons.py` (step name and reason in both languages). `test_reasons.py` fails
   until every logged step has one.
4. If it is slow, wrap the heavy call with `step_cache.run(...)`.
5. Bump `CACHE_VERSION` in `agent/answer_cache.py` if it changes existing answers.
6. Add a unit test (offline) and an evaluation question; run `pytest` and `scripts.run_eval`.

### Add a regulation document
1. Put the PDF in `docs_server/documents/` and add one row to `catalogue.csv` (only catalogued PDFs are indexed).
2. Restart the app (the index is rebuilt when PDFs or the catalogue change) or run `python -m docs_server.build_index`.
3. Check `docs_server/index_report.csv` for scanned pages (no OCR) and fixed reversed-Arabic lines.
4. Run `python -m scripts.calibrate_docs` and set `DOCS_MIN_SIMILARITY` in `.env` if it suggests a new value.
5. If you change the indexing code, bump `build_index.INDEX_VERSION`.

`python -m scripts.download_documents` re-downloads the 5 MoLG regulations (list at the top of the script).

### Update PCBS data / add missing localities
- Run `python -m scripts.prepare_localities` to rebuild `localities.csv`, `population.csv`, `governorates.csv`,
  `enrolment.csv` and the region outlines from the PCBS pages.
- Localities it could not place are in `localities_review.csv`: type their lat / lon there and run it again.
  Never invent coordinates.
- A new PCBS Excel table: save it in `pcbs_server/raw/`, edit the SETTINGS block of `pcbs_server/prepare_data.py`
  (file, sheet, columns) and run `python -m pcbs_server.prepare_data`.
- Changing the CSV files changes the data version, so saved answers are not reused.

### Refresh OpenStreetMap data
- `python -m scripts.load_osm` downloads the Geofabrik extract (~120 MB, kept in `cache/geofabrik/`), saves
  facilities and roads for all of Palestine, buildings for Ramallah & Al-Bireh, builds the routing network and clears
  saved answers. Options: `--buildings <governorate>` (buildings for another governorate before a demo), `--force`
  (download again), `--boundaries` (fetch locality outlines from Nominatim), `--outlines` (take outlines from the extract).
- To start from nothing: `python -m geo.db --clear-cache`.

### Make a new database seed
With the database running, from the project folder:
```bash
docker compose exec -T db pg_dump -U palgis -d palgis --no-owner --no-privileges -t boundaries -t osm_fetch \
  -t facilities -t feature_fetch -t buildings -t roads | gzip -9 > db/seed/20_palgis_osm_cache.sql.gz
```
Keep each file under 50 MB (GitHub refuses files over 100 MB): split into `21_…`, `22_…` if needed.
Test it on an empty database before committing.

### Change the system prompt
Edit `agent/prompts.py` (rules are numbered). The prompt is part of the data version, so saved answers are
invalidated automatically. Run the evaluation afterwards.

### Add an interface text
Add the key to both `frontend/src/i18n/ar.ts` and `en.ts` (the build fails if they differ).

### Update the diagrams
Edit the Mermaid text in `docs/diagrams/*.md`, then export the images with
[mermaid-cli](https://github.com/mermaid-js/mermaid-cli) and the settings in `docs/diagrams/mermaid.json`
(natural size, wider labels). `mmdc` reads Markdown directly and writes one image per diagram:
```bash
npm install @mermaid-js/mermaid-cli           # in any folder outside the project
# optional: use your installed Chrome instead of downloading one
#   PUPPETEER_SKIP_DOWNLOAD=1 before install, and a puppeteer.json with {"executablePath": "<path to chrome>"} (-p puppeteer.json)
npx mmdc -i docs/diagrams/architecture.md -o docs/diagrams/img/architecture.png -c docs/diagrams/mermaid.json -s 2 -b white
```
Rename the outputs (`architecture-1.png`, …) to the names the pages use (`architecture_context.png`, …).
Keep Arabic out of the diagram labels: the image renderer draws mixed Arabic / English in the wrong order.

## 6. Troubleshooting (development)

| Problem | Cause / fix |
|---|---|
| Tests skipped "PostGIS not running" | `docker compose up -d db` |
| Answers come back instantly with ⚡ while testing a change | Saved answers: use Recompute, `SAVED_RESULTS=0`, or `python -m geo.db --clear-cache` |
| "Groq usage limit" all the time | The free daily token quota is used up (200,000 tokens per model); wait, or test with saved answers |
| A route says "network being prepared" | The routing network is built in the background after start (~20 s) |
| An MCP server shows "Error" | `python -m scripts.check_servers`; switch one off with `DISABLE_SERVERS` |
| Old data after pulling a new seed | The seed loads only into an empty volume: run `scripts.load_osm`, or `docker compose down -v` (**deletes the local database**) |

More start-up problems: [setup_guide.md](setup_guide.md#a-with-docker-recommended).


# OSM MCP server: tools and how PalGIS uses them

Server: `jagan-shanmugam/open-streetmap-mcp`, PyPI `osm-mcp-server` **0.1.1**, started as
`osm-mcp-server` (stdio). Tools were listed on first connection (`scripts/check_servers.py` prints them):

| Tool | Arguments | Used by PalGIS? |
|---|---|---|
| `geocode_address` | address | **Yes – place names in route questions** (`fastest_route`; only results inside Palestine are kept; Nominatim limited to Palestine is the fallback). Not for locality boundaries (they need `polygon_geojson=1`, which this tool does not request) |
| `reverse_geocode` | latitude, longitude | No |
| `find_nearby_places` | latitude, longitude, radius, categories, limit | No – nodes only, and it truncates to `limit` before filtering |
| `search_category` | category, min/max latitude/longitude, subcategories | **Yes – all facility lookups** |
| `find_schools_nearby` | latitude, longitude, radius, education_levels | No – also returns kindergartens/universities |
| `get_route_directions` | – | No – routes are computed in our own PostGIS with pgRouting (`geo/routing.py`), on the saved roads, so they work offline and the numbers come from SQL |
| `suggest_meeting_point`, `explore_area`, `analyze_commute`, `find_ev_charging_stations`, `analyze_neighborhood`, `find_parking_facilities` | – | No (out of scope) |

## Mapping our needs to real tools

| Our need | Call |
|---|---|
| Schools | `search_category(category="amenity", subcategories=["school"], bbox)` |
| Health facilities | `search_category("amenity", ["hospital","clinic","doctors"])` + `search_category("healthcare", ["centre"])` |
| Pharmacies | `search_category("amenity", ["pharmacy"])` |
| Parks and playgrounds | `search_category("leisure", ["park","playground"])` |
| Locality polygon | Nominatim directly in `geo/helpers.get_locality_boundary`, then named areas from the Geofabrik extract (`scripts.load_osm --outlines`); saved in `boundaries` |

All four categories are available. **Gap found:** `search_category` asks Overpass for nodes, ways and
relations with `out body`, which returns no coordinates for ways/relations, so it **drops every
facility mapped as an area** (common for schools and parks). We therefore use the allowed fallback
`geo/osm_fallback.py` for ways/relations (`out center bb`), merge with the server's points and
de-duplicate (same name within 100 m, or a point inside an area of the same type).

**Second gap (found 2026-12-04):** overpass-api.de now answers **406 Not Acceptable** to requests
without a User-Agent. osm-mcp-server 0.1.1 sends none and has the overpass-api.de address hard-coded,
so its `search_category` fails every time. Following the ERD's mitigation ("call Overpass from a small
helper"), `agent/osm_data.py` still asks the MCP server first, and when that call fails it takes the
points from `geo/osm_fallback.py` too. The helper sends our own User-Agent and tries several public
Overpass servers in turn (`OVERPASS_URLS` in `.env`; default: overpass-api.de, overpass.private.coffee,
maps.mail.ru), starting with the last one that worked, because the main server is often overloaded
(502 / timeouts). The tool log shows the source of each result («OSM MCP server + Overpass areas»,
«Overpass helper (the OSM MCP server failed)» or «PostGIS cache»). When OSM is switched **off**
(`"enabled": false` or `DISABLE_SERVERS=osm`), there is no fallback: the app says OSM is unavailable
(test question 20).

## Why the model does not call OSM tools directly

The raw OSM results include every OSM tag and can be thousands of tokens, which breaks Groq's
per-minute token limits and would tempt the model to count or measure itself. The agent's
analysis tools (`find_facilities`, `nearest_facilities`, `coverage_gap`, `facility_rates`,
`locality_report` in `agent/tools.py`) call `search_category` through the MCP client, cache the
results in PostGIS (tables `osm_fetch` + `facilities`), do all maths in PostGIS through `geo/helpers.py`,
and return a short summary to the model.
Every call still appears in the tool log.

## Usage policy

Nominatim: own User-Agent, ≤ 1 request/second, results cached (PostGIS table `boundaries`).
Overpass: own User-Agent, results saved in PostGIS (tables `osm_fetch` + `facilities`) and reused for 7 days for
any area inside a saved download; older saved data are used when OpenStreetMap cannot be reached.
`python -m scripts.load_osm` saves facilities and roads for all of Palestine from the Geofabrik extract (run it before a demo). Attribution
"© OpenStreetMap contributors" is always shown on the map and in the report.


# PalGIS Assistant – Reference

Exact facts to look up: tools, API, database, settings, commands and defaults.
For explanations, see the [system design](system_design.md).

Contents: [Tools](#1-tools-the-model-can-call) · [MCP servers](#2-mcp-servers) · [HTTP API](#3-http-api) ·
[Database](#4-database-tables) · [Data files](#5-data-files) · [Settings](#6-settings-env) ·
[Commands](#7-commands) · [Defaults](#8-defaults-and-fixed-values)

---

## 1. Tools the model can call

18 tools in total: 10 written by us, 6 PCBS tools and 2 ArcGIS tools. The ArcGIS tools are offered only when that
server starts. Every tool also takes an optional `reason` (one sentence: why this step is needed).

**Analysis tools** (`agent/tools.py`)

| Tool | Inputs | What it does |
|---|---|---|
| `set_study_area` | `locality_name` | Sets the study area to a locality (OSM outline, or an approximate 2 km circle) |
| `find_facilities` | `facility_type`, `radius_m?` | Lists and counts mapped facilities in the study area, draws them |
| `nearest_facilities` | `facility_type`, `n=3` | The n nearest facilities to the clicked point (or the locality centre), straight-line metres |
| `coverage_gap` | `facility_type?`, `distance_m?` | Parts of the area farther than the distance from every facility: dunams and %, drawn in red |
| `built_up` | `include` = both / buildings / roads | Building count and footprint (dunams, %), road length per class (km) |
| `buildings_near_road` | `distance_m=100`, `road_name?` | Buildings within a distance of a named road (or the route / nearest road) |
| `fastest_route` | `to_place?`, `from_place?`, `to_facility_type?` | Fastest driving route on mapped roads: km, estimated minutes, street list |
| `facility_rates` | `localities[]`, `facility_types?` | Facility counts and facilities per 1,000 residents; compares localities |
| `locality_report` | `locality_name?` | Builds the one-page locality report |
| `search_documents` | `query`, `municipality?`, `doc_type?` | Searches the regulations (calls the docs MCP server); returns cited passages |

`facility_type` is one of `schools`, `health`, `pharmacies`, `parks` (OSM tags in `geo/osm_fallback.py`).

**PCBS tools** (`pcbs_server/server.py`). Each returns `{status: "ok", value, unit, year, data_type, geography,
source_title, source_url}` or `{status: "not_available", reason, suggestion}`.

| Tool | What it does |
|---|---|
| `list_layers` | The layer catalogue (what data exists, coverage, source) |
| `find_locality` | Finds a locality by Arabic or English name; returns several if ambiguous |
| `get_population` | Population of a locality for a year 2017–2026 |
| `population_change` | Change between two years for one or more localities |
| `get_census_indicator` | 2017 census figure (governorate level): `pop_total`, `age_5_9`, `age_10_14`, `age_5_14_share` |
| `get_enrolment` | Basic-stage students per governorate and school year |

**ArcGIS tools** (`arcgis_server/server.py`, off while `GEOMOLG_LANDUSE_URL` is empty): `describe_landuse_layer`,
`landuse_at_point(lat, lon)`.

---

## 2. MCP servers

Configured in `mcp_servers.json`, started once by `agent/mcp_hub.py` (stdio). A server that fails to start, or does
not answer within 20 s, is marked unavailable. To switch a server off, set `"enabled": false` in `mcp_servers.json`
(e.g. to demo the "OSM unavailable" case) or use `DISABLE_SERVERS=osm,arcgis`.

| Server | Code | Tools | Given to the model |
|---|---|---|---|
| `osm` | PyPI `osm-mcp-server` 0.1.1 (not ours, see [osm_tools.md](osm_tools.md)) | `search_category` and others | No – used inside our tools |
| `pcbs` | `pcbs_server/` | 6 (above) | Yes, all |
| `docs` | `docs_server/` | `list_documents`, `search_documents`, `get_passage` | Through our `search_documents` wrapper |
| `arcgis` | `arcgis_server/` | 2 (above) | Yes, when running |

---

## 3. HTTP API

Base URL `http://localhost:8000`. Interactive documentation: `/docs`. Calls about a conversation (marked ●) need
the header `X-Session-Id: <uuid>`; the web app creates one per browser. `health`, `status`, `meta`, `documents` and
`passage` do not.

| Method | Path | Body / query | Purpose |
|---|---|---|---|
| GET | `/api/health` | – | `ok` (Docker health check) |
| GET | `/api/status` | – | Status of each MCP server, PostGIS and the Groq models |
| GET | `/api/meta` | – | Localities, facility types, server status, models |
| GET | `/api/state` ● | – | Current conversation: study area, map layers, table, chart, messages |
| POST | `/api/ask` ● | `{question, language, refresh}` | Ask a question; `refresh: true` = recompute instead of using a saved answer |
| POST | `/api/area/locality` ● | `{pcbs_code}` | Study area = a locality |
| POST | `/api/area/point` ● | `{lat, lon, radius_m?}` (50–5,000 m) | Study area = a clicked point with a radius |
| POST | `/api/area/polygon` ● | `{geometry}` | Study area = a polygon drawn on the map |
| POST | `/api/area/radius` ● | `{radius_m}` | Change the radius around the clicked point |
| POST | `/api/route/points` ● | `{start: [lat, lon], end: [lat, lon]}` | Remember route points A and B (`null` removes one) |
| POST | `/api/clear` ● | – | Clear the conversation: study area, messages, answer reports |
| POST | `/api/report` ● | `{language}` | Build the one-page report for the current locality |
| GET | `/api/report` ● | `lang` | Locality report page (HTML) |
| GET | `/api/report/answer/{id}` ● | `lang`, `ai=true`, `refresh=false` | Report of one answer (HTML); `ai=false` = data only, `refresh=true` = rewrite the text |
| GET | `/api/documents` | – | Indexed documents and the indexing report |
| GET | `/api/passage` | `doc_id`, `page` | Full text of one page (for citations) |

The exact request bodies are in `/docs` (generated from `backend/main.py`).

---

## 4. Database tables

PostgreSQL 17 + PostGIS 3.6 + pgRouting, database `palgis` (`geo/db.py` creates the tables). Open them in QGIS at
`localhost:5433`, user / password `palgis`.

| Table | Content | Rows now |
|---|---|---|
| `regions` | West Bank and Gaza outlines (`PS-WB`, `PS-GZ`) and 16 governorates | 18 |
| `boundaries` | Locality outlines (OSM) or approximate 2 km circles (`approximate = true`) | 459 (149 outlines) |
| `osm_fetch`, `facilities`, view `facilities_latest` | Facility downloads and points | schools 1,978 · health 801 · pharmacies 986 · parks 2,622 |
| `feature_fetch`, `roads`, `buildings` | Road and building downloads | 78,074 roads · 27,265 buildings (Ramallah & Al-Bireh) |
| `road_edges`, `road_nodes` | Routing network: roads cut at junctions, with length and time cost | 842,632 edges |
| `answer_cache` | Saved answers (key, data version, meaning, result, session changes, hits) | – |
| `step_cache` | Saved heavy steps | – |

The seed (`db/seed/*.sql.gz`) holds `boundaries`, `osm_fetch`, `facilities`, `feature_fetch`, `buildings` and `roads`. `regions` is loaded from `geo/data/palestine_regions.geojson` and the routing network is built by the app on start; the two cache tables start empty.

---

## 5. Data files

| File | Content |
|---|---|
| `pcbs_server/data/localities.csv` | 463 localities: PCBS code, Arabic / English name, other spellings, governorate, type, lat / lon |
| `pcbs_server/data/population.csv` | Population per locality, 2017–2026 (PCBS projections) |
| `pcbs_server/data/governorates.csv` | The 16 governorates |
| `pcbs_server/data/census_2017.csv` | Census 2017 indicators (Ramallah & Al-Bireh governorate) |
| `pcbs_server/data/enrolment.csv` | Basic-stage students per governorate |
| `pcbs_server/data/layer_catalogue.csv` | What each data layer is, its coverage and source |
| `pcbs_server/data/localities_review.csv` | 68 localities that could not be placed automatically (fill lat / lon to add them) |
| `geo/data/palestine_regions.geojson` | Governorate and region outlines |
| `docs_server/documents/catalogue.csv` + PDFs | The 6 indexed documents (5 MoLG regulations + Ramallah permit leaflet) |
| `tests/test_questions.csv`, `tests/results.csv` | The 45 evaluation questions and the latest results |

Where each dataset comes from, and its licence: [data_sources.md](data_sources.md).

---

## 6. Settings (`.env`)

Copy `.env.example` to `.env`. Only `GROQ_API_KEY` is required.

| Variable | Default | Meaning |
|---|---|---|
| `GROQ_API_KEY` | – | Groq key (keep it out of git) |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Main model (Groq retires models: `scripts.check_servers` tells you if one is gone) |
| `GROQ_FALLBACK_MODEL` | `openai/gpt-oss-20b` | Used once when the main model is rate-limited |
| `GROQ_CACHE_MODEL` | `openai/gpt-oss-20b` | Turns a question into its "meaning" for saved answers |
| `GROQ_REPORT_MODEL` | `qwen/qwen3.8-27b` | Writes answer reports and reads the map image, so it must accept images (`gpt-oss` cannot). If it fails, `GROQ_MODEL` writes the text without the image; then data only |
| `EMBED_MODEL` | `intfloat/multilingual-e5-base` | Embedding model for document search (`fake` in tests) |
| `DOCS_MIN_SIMILARITY` | `0.80` | Minimum similarity for a passage to count (calibrate with `scripts.calibrate_docs`) |
| `DATABASE_URL` | Docker sets it | `postgresql://palgis:palgis@localhost:5433/palgis` when running without Docker |
| `OVERPASS_URLS` | 3 public servers | Overpass servers for on-demand downloads, tried in order |
| `GEOFABRIK_URL` | Geofabrik "Israel and Palestine" extract | Source of the bulk OSM load |
| `SAVED_RESULTS` | `1` | `0` turns the answer and step caches off |
| `DISABLE_SERVERS` | empty | Comma-separated MCP servers to switch off |
| `GEOMOLG_LANDUSE_URL` | empty (in `mcp_servers.json` → `arcgis.env`) | ArcGIS land-use layer URL (`https://…/arcgis/rest/services/…/MapServer/0`); empty = off |
| `DOCS_INDEX_DIR`, `FRONTEND_DIST` | project folders | Where the search index and the built web app are |

---

## 7. Commands

Run from the project folder. With Docker, prefix Python commands with `docker compose run --rm app`.

| Task | Command |
|---|---|
| Start everything | `docker compose up --build` → <http://localhost:8000> |
| Stop | `Ctrl+C` or `docker compose down` (never `down -v` unless you want to delete the database) |
| Unit tests (offline) | `pytest` |
| Check servers, PostGIS and Groq models | `python -m scripts.check_servers` |
| Evaluation (45 questions → `tests/results.csv`) | `python -m scripts.run_eval` (`--only N1 N2`, `--model …`) |
| Ask from the command line | `python -m agent.cli "كم عدد الصيدليات في البيرة؟"` |
| Database status / clear saved OSM data and results | `python -m geo.db` / `python -m geo.db --clear-cache` |
| Load OSM facilities, roads, routing network (Geofabrik) | `python -m scripts.load_osm` (`--force`, `--buildings <governorate>`, `--boundaries`, `--outlines`) |
| Rebuild the PCBS locality files | `python -m scripts.prepare_localities` |
| Convert PCBS Excel to CSV | `python -m pcbs_server.prepare_data` |
| Download the MoLG PDFs and index them | `python -m scripts.download_documents` (`--force`, `--no-index`) |
| Rebuild the document index | `python -m docs_server.build_index` |
| Pick `DOCS_MIN_SIMILARITY` | `python -m scripts.calibrate_docs` |
| Web app development server | `cd frontend && npm run dev` → <http://localhost:5173> |
| Type check + build / lint the web app | `npm run build` / `npm run lint` |

---

## 8. Defaults and fixed values

| Item | Value |
|---|---|
| Coverage-gap distance | health 1,000 m · schools, pharmacies, parks 500 m (straight line) |
| Population year | 2026 (latest PCBS projection) |
| Fallback locality boundary | 2 km circle around the PCBS centre, labelled approximate |
| Measurement CRS / display CRS | EPSG:32636 / EPSG:4326 · 1 dunam = 1,000 m² |
| Model settings | temperature 0, max 6 tool calls per question, last 4 turns of history |
| MCP call timeout | 20 s |
| Saved results and OSM downloads | kept 7 days |
| Sessions | in memory, forgotten after 12 hours unused |
| Route speeds (km/h) | motorway 90 · trunk 70 · primary 55 · secondary 45 · tertiary 35 · unclassified 30 · residential 25 · service 15 · living street 10 · other 25 |


# Setup guide

## A. With Docker (recommended)

1. Install Docker Desktop (Windows/Mac) or Docker Engine + compose plugin (Linux).
   On Windows, Docker Desktop must be running (whale icon in the tray).
2. In the project folder: copy `.env.example` to `.env` and put your Groq key in it.
3. `docker compose up --build` → open <http://localhost:8000> (API documentation at `/docs`).
   This starts the PostGIS database (`db`) and the app (`app`); the app waits until the database is ready.
4. Optional, once: download and index the regulation PDFs:
   `docker compose run --rm app python -m scripts.download_documents`

Troubleshooting

| Symptom | Fix |
|---|---|
| `port is already allocated` | another app uses 8000: change `"8000:8000"` to `"8080:8000"` in `docker-compose.yml` and open :8080. If it is the database port 5433, change `"127.0.0.1:5433:5432"` to another free host port (and `DATABASE_URL` in `.env` if you run without Docker) |
| "PostGIS is not reachable" / «قاعدة البيانات المكانية غير متاحة» | the `db` container is not running: `docker compose up -d db`, then check with `docker compose run --rm app python -m geo.db` |
| Answer says GROQ_API_KEY is missing | create `.env` (not `.env.example`) and restart: `docker compose up` |
| "Groq rate limit" message | Groq's free tier allows about 8,000 tokens per minute and 200,000 tokens per day per model. The app retries 3 times, then switches once to the fallback model. A per-minute limit clears in a minute; a used-up daily quota resets the next day (saved ⚡ answers still work) |
| Map is grey | the browser needs internet for map tiles and the Leaflet library |
| `osm: error` in "حالة الخوادم" | the OSM server could not start; other features still work. Run `scripts.check_servers` |
| Building questions outside Ramallah & Al-Bireh are slow the first time | buildings there are downloaded on demand from public Overpass and then saved for 7 days. Preload a governorate with `scripts.load_osm --buildings <governorate>` and ask the demo questions once before the demo |
| Ran an older version before: no data outside Ramallah, or no routes | the seed is loaded only into an EMPTY database volume, so your old one was kept. Either `docker compose run --rm app python -m scripts.load_osm` (downloads the OSM extract, a few minutes), or `docker compose down -v` then `docker compose up --build` (**deletes your local database**, which only holds downloaded map data and saved answers) |
| Need to reset cached OSM data | `docker compose run --rm app python -m geo.db --clear-cache` (or delete everything, database included: `docker compose down -v`) |

## B. Without Docker (Windows or Linux)

Requires **Python 3.13** (the OSM MCP server needs ≥ 3.13), **Node.js 22+** (to build the React app)
and the PostGIS database. The easiest way is
to run only the database in Docker: `docker compose up -d db` (it listens on `localhost:5433`).
`DATABASE_URL` in `.env` already points there.

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate        Linux/Mac:  source .venv/bin/activate
pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
copy .env.example .env     # Linux: cp .env.example .env   – then add your key
cd frontend && npm install && npm run build && cd ..   # builds frontend/dist, served by the backend
python scripts/start.py    # backend + app on http://localhost:8000
```
While changing the interface, use `cd frontend && npm run dev` instead (http://localhost:5173, live reload).

Run tests with `pytest`. Run every other script with `python -m scripts.<name>` from the project folder.

## C. Looking at the data in QGIS

*Layer → Add Layer → Add PostGIS Layers → New*: host `localhost`, port `5433`, database `palgis`,
user `palgis`, password `palgis`. Add `boundaries` (locality polygons), `facilities_latest`
(mapped facilities), `buildings`, `roads` and `road_edges` (the routing network). Use QGIS's *Measure line* tool to
check distances from the app (ERD N3); measure areas in EPSG:32636 (set the project CRS to WGS 84 / UTM zone 36N).

## D. Testing a custom MCP server with MCP Inspector

```bash
npx @modelcontextprotocol/inspector python -m pcbs_server.server
npx @modelcontextprotocol/inspector python -m docs_server.server
```
(Run from the project folder, with the virtual environment active. Needs Node.js.)

## E. Demo checklist

1. No yellow SAMPLE banner (all PCBS rows are official).
2. `scripts.check_servers` passes.
3. The seeded database already has the OSM data. For buildings in another governorate run
   `docker compose run --rm app python -m scripts.load_osm --buildings <governorate>`. Then ask the demo questions
   once before presenting (`demo_questions.txt`): they are saved and come back instantly (⚡).
4. Demo (build prompt §14): report on Ramallah with 1 km health gap → «غيّر المسافة إلى 800 متر» →
   «قارن مع البيرة» → «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟» → open the cited page → «📄 التقرير».


# PalGIS Assistant – System design

This document explains **how the system is built and why**. It follows a shortened
[arc42](https://arc42.org/overview) template; the diagrams use the [C4 model](https://c4model.com/).
Editable diagram sources: [`diagrams/architecture.md`](diagrams/architecture.md), [`diagrams/sequence.md`](diagrams/sequence.md).

Contents: [1 Goals](#1-introduction-and-goals) · [2 Constraints](#2-constraints) · [3 Context](#3-context-and-scope) ·
[4 Solution strategy](#4-solution-strategy) · [5 Building blocks](#5-building-blocks) · [6 Runtime](#6-runtime-view) ·
[7 Deployment](#7-deployment-view) · [8 Cross-cutting concepts](#8-cross-cutting-concepts) ·
[9 Decisions](#9-architecture-decisions) · [10 Quality and evaluation](#10-quality-and-evaluation) ·
[11 Risks and limitations](#11-risks-limitations-and-technical-debt) · [12 Glossary](#12-glossary)

---

## 1. Introduction and goals

**What it is.** A bilingual (Arabic / English) AI assistant that answers spatial planning questions about
Palestinian localities. The user asks in plain language («كم عدد المدارس في نابلس؟», "Which parts of Jenin are more
than 1 km from a health centre?"), and gets a short answer, an interactive map, a table or chart, the sources, every
step taken with the reason for it, and a printable one-page report.

**Who it is for.** Municipal planners and decision makers without GIS skills.

**Coverage.** The West Bank and the Gaza Strip: 463 PCBS localities in 16 governorates (East Jerusalem J1 is not
included; see [§11](#11-risks-limitations-and-technical-debt)).

**Main capabilities**

| Capability | Example question |
|---|---|
| Facilities in an area (schools, health, pharmacies, parks) | «كم عدد الصيدليات في جنين؟» |
| Nearest facilities to a point | "Nearest pharmacy to this point" (after clicking the map) |
| Coverage gap (areas too far from a facility) | «حدد المناطق في رام الله التي تبعد أكثر من 1 كم عن أقرب مركز صحي» |
| Population, change, census, enrolment (PCBS) | "How did the population of Hebron change from 2017 to 2026?" |
| Facilities per 1,000 residents, comparisons | «قارن عدد المدارس لكل 1000 نسمة بين نابلس وجنين» |
| Buildings and roads (counts, footprint, lengths) | «كم مبنى يقع ضمن 100 م من شارع الإرسال؟» |
| Fastest driving route | "Fastest route from Nablus to Ramallah" |
| Rules and regulations (cited from official PDFs) | «ما هي الارتدادات المطلوبة في منطقة سكن أ؟» |
| One-page locality report and per-answer report | «أعطني تقريراً عن بيت لحم» |

**Quality goals (top 3)**

1. **Trustworthy numbers.** Every figure comes from code or a source, never from the language model, and is traceable.
2. **Understandable.** Every answer shows its steps and why each one was needed; the code is readable by beginners.
3. **Robust.** If OpenStreetMap, GeoMOLG or Groq fails, the app explains it clearly in the user's language and keeps working.

---

## 2. Constraints

| Constraint | Consequence |
|---|---|
| University project: 3 students, little GIS experience, 2-week deadline | Simple code, short functions, no clever abstractions |
| Free / open services only | Groq free tier (rate limits), OpenStreetMap, PCBS public tables |
| Groq free tier: ~8,000 tokens/min and 200,000 tokens/day per model | Saved results, a fallback model, short tool summaries |
| Must run on a student laptop with one command | Docker Compose, two containers, database seeded on first start |
| Arabic is the main language | RTL interface, Arabic document search, bilingual messages everywhere |
| Out of scope | Parcels, walking / transit routing, live traffic, checkpoints, neighbourhoods, user accounts, data editing |

---

## 3. Context and scope

![System context](diagrams/img/architecture_context.png)

| Neighbour | What is exchanged | When |
|---|---|---|
| User (browser) | Questions, map selections → answers, maps, tables, reports | Every request |
| Groq API | Prompts and tool schemas → tool calls and answer text; map image → report text | Every new question / report |
| OpenStreetMap | Facilities, roads, buildings, outlines, place names | Bulk load from the Geofabrik extract; on-demand Overpass / Nominatim |
| PCBS | Population projections 2017–2026, census 2017, enrolment | Downloaded once into CSV files |
| Ministry of Local Government | Building regulations (PDF) | Downloaded once and indexed |
| GeoMOLG ArcGIS | Master-plan land use at a point | Optional; switched off (no public URL) |

---

## 4. Solution strategy

| Problem | Approach |
|---|---|
| Understand free-form Arabic / English questions | An LLM **agent** (LangChain `create_agent` + Groq `gpt-oss-120b`) chooses among 18 tools |
| Correct numbers | The model never computes: tools run tested SQL in **PostGIS**, measured in EPSG:32636 (metres) |
| Connect different data sources the same way | **MCP servers** for PCBS, documents, OSM and ArcGIS, started once and kept open |
| Answer rules questions without inventing | **Hybrid RAG** (vectors + BM25) over the official PDFs; answers cite title, page and article |
| Driving routes | **pgRouting** on the OSM road network (Dijkstra, time cost from speed per road class) |
| Slow / limited LLM and APIs | **Saved results** (answer cache by meaning + step cache), data saved in PostGIS, fallback model |
| Explainability | A **tool log** with a reason for every step, shown in the chat and the report |

---

## 5. Building blocks

![Containers](diagrams/img/architecture_containers.png)

| Block | Folder / file | Responsibility | Owner |
|---|---|---|---|
| Web app | `frontend/` | React + TypeScript SPA: chat, Leaflet map and drawing, tables, charts, report and documents pages, AR/EN | Student C |
| Backend API | `backend/main.py`, `backend/sessions.py` | FastAPI endpoints, per-user sessions, answer snapshots | Student C |
| Reports | `backend/report.py`, `backend/answer_report.py`, `backend/ai_report.py` | Locality report, per-answer report, AI-written report text with number check | Student C |
| Agent | `agent/agent.py`, `agent/prompts.py` | Runs the model with the tools, fallback model, error messages | Student A |
| Analysis tools | `agent/tools.py` | The 10 tools we wrote (study area, facilities, gap, route, …) | Student A |
| Saved results | `agent/answer_cache.py`, `agent/step_cache.py` | Answer cache by meaning, cache of heavy SQL steps | Student A |
| Tool log and reasons | `agent/tool_log.py`, `agent/tool_reasons.py` | Logs each step with its reason, in both languages | Student A |
| MCP hub | `agent/mcp_hub.py`, `mcp_servers.json` | Starts the 4 MCP servers once and keeps their sessions open | Student A |
| OSM data access | `agent/osm_data.py`, `agent/built_data.py` | Facilities, buildings and roads, saved in PostGIS | Student A |
| Spatial library | `geo/helpers.py`, `geo/routing.py`, `geo/palestine.py`, `geo/db.py` | Spatial SQL, routing, Palestine outline, tables | Student A |
| OSM downloads | `geo/osm_extract.py`, `geo/osm_fallback.py`, `scripts/load_osm.py` | Geofabrik extract (bulk), Overpass (on demand) | Student A |
| PCBS server | `pcbs_server/` | 6 MCP tools over the PCBS CSV files | Student B |
| Documents server | `docs_server/` | PDF indexing and hybrid search (3 MCP tools) | Student B |
| ArcGIS server | `arcgis_server/` | 2 MCP tools for GeoMOLG land use (off) | Student A |
| Database | `db/` | PostgreSQL 17 + PostGIS 3.6 + pgRouting image and seed data | Student A |

The full list of tools, endpoints and tables is in the [reference](reference.md).

---

## 6. Runtime view

### 6.1 Asking a question (`POST /api/ask`)

![Asking a question](diagrams/img/sequence_ask.png)

1. The web app sends the question, the interface language and the session id.
2. A small model call turns the question into a fixed "meaning" (task, places, facility types, numbers). Code turns
   places into PCBS codes and builds a key. If the same key was answered in the last 7 days, the saved answer is
   returned at once (no tools, no big model), marked ⚡ with a «إعادة الحساب» (Recompute) button.
3. Otherwise the main model receives the system prompt, the last 4 turns, the question and the tool schemas.
   It calls tools (at most 6), each with a short reason. PCBS tools go straight to the PCBS MCP server; the analysis
   tools run spatial SQL in PostGIS and download OSM data only when it is not saved yet.
4. Tools return short JSON summaries to the model and put the map layers, tables and charts in the session.
5. The model writes the answer in the user's language. If it is worth saving (no error, no failed step, no question
   back to the user), it is stored. The backend keeps a snapshot for the answer's report.

### 6.2 The answer report (`GET /api/report/answer/{id}`)

![Answer report](diagrams/img/sequence_report.png)

A vision model writes the title, summary, findings and up to 3 recommendations from the question, the answer, the
tool results and the map image. `check_numbers` removes every sentence containing a number that is not in those
inputs. If the model fails, the report shows the data only. The user prints it or saves it as PDF.

### 6.3 Failure behaviour

| Failure | What the user sees |
|---|---|
| Groq rate limit on the main model | ⏳ notice; the question is answered by the fallback model |
| Both models limited | ⚠️ "Groq usage limit reached, wait a minute" (in the user's language) |
| An MCP server does not start or answer in 20 s | That server is marked unavailable in the status panel; the rest works |
| OpenStreetMap unreachable | An older saved download is used and its date is given; otherwise a clear message |
| PostGIS down | Banner «قاعدة البيانات المكانية غير متاحة» / "The spatial database is not available" |
| Place not found / ambiguous | The assistant asks which locality is meant |

---

## 7. Deployment view

```
Laptop (Docker Desktop)
├── container db    palgis-db         PostgreSQL 17 + PostGIS 3.6 + pgRouting   host port 127.0.0.1:5433
│     volume pg-data                  (seeded from db/seed/*.sql.gz on first start)
└── container app   palgis-assistant  Python 3.13: FastAPI + built React app + agent + 4 MCP servers (stdio)
      port 8000                       http://localhost:8000  (API docs: /docs)
      volumes  .:/app (project folder), hf-models (embedding model), docs-index (search index)
```

- `docker compose up --build` builds both images; the app waits until the database is healthy.
- On first start with an empty volume, the database loads the seed (`db/seed/`): locality outlines, facilities and
  roads for all of Palestine, and buildings for Ramallah & Al-Bireh. The app then loads the governorate outlines
  from `geo/data/` and builds the routing network in the background (about 20 s); route questions asked before that
  get a "road network is being prepared" message.
- The Groq key is read from `.env` (never committed). The app is meant for local use; it has no login.

---

## 8. Cross-cutting concepts

### 8.1 Coordinates and measurement
Geometry is stored in EPSG:4326 (longitude / latitude) and **measured in EPSG:32636** (UTM zone 36N, metres) with
`ST_Transform`. 1 dunam = 1,000 m². In Python, geometries are GeoJSON dicts; all geometry work is SQL in PostGIS.

### 8.2 Numbers come from code, not from the model
The model chooses tools and words. Counts, areas, distances, rates and percentages come from tools and SQL. Report
text written by the model is checked by `check_numbers` (sentences with unknown numbers are removed).

### 8.3 Rules answers only from retrieved passages
Rules questions use `search_documents` (hybrid: ChromaDB vectors with `multilingual-e5-base` + BM25 with light
Arabic stemming, merged by reciprocal-rank fusion). Answers cite «(المصدر: العنوان، صفحة …، المادة …)». If nothing
relevant is found (similarity below `DOCS_MIN_SIMILARITY`), the assistant says so instead of guessing.

### 8.4 Data honesty
- OSM results are called "mapped facilities" (المرافق المسجّلة على الخريطة): "not found" does not mean "does not exist".
- PCBS figures carry their year, type (census / projection / administrative) and source. Gaza figures are pre-war projections.
- Sample rows (if any) are labelled, and the interface shows a warning banner.
- Localities without an OSM outline use a 2 km circle around the PCBS centre, labelled "approximate".

### 8.5 Two languages
Every interface text is in `frontend/src/i18n/ar.ts` and `en.ts` (type-checked to match); every fixed backend message
exists in both languages. The answer language follows the question. Arabic is right-to-left.

### 8.6 Explainability (steps and reasons)
Every tool the model can call has an optional `reason` argument. Each logged step stores the model's reason and a
fixed bilingual explanation from `agent/tool_reasons.py`. The chat shows them under «كيف حصلنا على هذه النتيجة؟»
("How did we get this result?") with a «لماذا؟» (Why?) column; the answer report repeats them.

### 8.7 Saved results
| Cache | Key | Kept | Notes |
|---|---|---|---|
| Answer cache (`answer_cache` table) | SHA-256 of the question's meaning (task, kind of answer, PCBS codes, facility types, numbers), plus the map selection when the answer can depend on it, plus the language | 7 days | Invalidated when data, catalogue, system prompt, tools or `CACHE_VERSION` change; shared by all users |
| Step cache (`step_cache` table) | Step name + inputs + dates of the OSM downloads used | 7 days | Coverage gap, built-up, buildings near road, fastest route |
| OSM downloads (`osm_fetch`, `feature_fetch`) | Bounding box (any saved box that covers it) | 7 days | Older copy used if OSM is unreachable |

`SAVED_RESULTS=0` turns the two result caches off. `python -m geo.db --clear-cache` empties them.

### 8.8 Privacy and security
- No user accounts. Each browser gets a random session id (`X-Session-Id`); conversations live in memory and are
  forgotten after 12 hours unused.
- Sent to Groq: the question, the last 4 questions and answers, short tool summaries, and (for reports) the map image.
  No personal data is needed to use the system.
- The API key lives only in `.env` (git-ignored). The database password is a local development password, and the
  database port is bound to `127.0.0.1`.
- The model cannot run SQL: tools use fixed, parameterised queries.

---

## 9. Architecture decisions

| # | Decision | Alternatives considered | Why |
|---|---|---|---|
| D1 | LLM agent with tools; the model never computes | Let the model answer directly | Numbers must be correct and traceable |
| D2 | PostGIS for all geometry (since 2026-12-03) | Shapely / GeoPandas in Python | One engine, exact metric measurement, needed by pgRouting |
| D3 | MCP for data sources | Direct function calls | One protocol for ready-made and own servers; failures isolated |
| D4 | Reuse the existing `osm-mcp-server` | Write our own OSM server | Required by the brief; less code |
| D5 | Bulk OSM load from the Geofabrik extract (2026-12-08) | Tiled Overpass downloads | Overpass cut busy answers short (lost about half the schools); the extract is complete and takes ~2 min |
| D6 | pgRouting, fastest driving route (2026-12-05) | External routing API | Works offline on our data; we can state the limits |
| D7 | Groq `gpt-oss-120b`, fallback `gpt-oss-20b`, temperature 0 | Paid APIs, local models | Free, fast, good tool calling |
| D8 | Hybrid RAG (vectors + BM25) | Vectors only | Arabic legal terms and article numbers match better with keywords |
| D9 | Answer cache by meaning, exact key only | Similarity search over questions | A wrong reuse is worse than recomputing |
| D10 | Docker Compose with a seeded database | Manual install | One command on any laptop |
| D11 | Our own small read-only ArcGIS MCP server | An existing one | No established open-source ArcGIS REST MCP server was found |
| D12 | Overpass fallback next to `osm-mcp-server` | MCP server only | Its `search_category` drops features mapped as areas and gets HTTP 406 (no User-Agent); see [osm_tools.md](osm_tools.md) |

---

## 10. Quality and evaluation

| Check | How | Result |
|---|---|---|
| Unit tests | `pytest`: fake LLM, fake OSM, fake embeddings, real PostGIS | 104 tests, all passing |
| Tool choice | `scripts/run_eval.py`: 45 questions in 10 categories (`tests/test_questions.csv`) | 42/45 (93%) used the expected tool; target ≥ 85% |
| Numbers | Expected values from separate SQL queries (EPSG:32636); QGIS check planned | Examples: 11 schools within 500 m of the test point; Ramallah health gap 2,868 dunams = 12.8% at 1,000 m |
| Report text | `check_numbers` removes sentences with numbers not in the inputs | Automatic, on every report |

The 3 misses: D6 (a nonsense rules question answered "no documents" without searching), 23 (land use: the layer is
off, the model listed layers instead of querying the point – the answer was still correct), N2 (Hebron was
ambiguous, the model asked a question back while on the rate-limited fallback model). Results: `tests/results.csv`.

---

## 11. Risks, limitations and technical debt

| Item | Effect | Mitigation / next step |
|---|---|---|
| OSM completeness | Counts are "mapped facilities"; Gaza data may be out of date | Stated in every answer |
| Locality outlines | 310 of 459 localities use a 2 km circle (no OSM outline) | Labelled "approximate"; add official PCBS boundaries |
| 68 localities without a map point | Not in the locality list | Fill lat/lon in `pcbs_server/data/localities_review.csv` and re-run |
| Census 2017 | Only Ramallah & Al-Bireh governorate | Add other governorates' tables |
| East Jerusalem (J1) | Not covered | Not in PCBS locality tables or OSM governorate outlines |
| "Best place to build" | Based only on distance to existing facilities (coverage gap); no land use, slope, price or ownership | Stated in the answer; add GeoMOLG land use and population density later |
| Routing | Estimated times, no traffic, one-way streets and checkpoints ignored, Gaza ↔ West Bank refused | Stated in every route answer |
| GeoMOLG land use | Server built, switched off | Set `GEOMOLG_LANDUSE_URL` when a public service is available |
| Groq free tier | About 10–20 new questions per day per model at heavy use | Saved results; shorter prompt; paid tier |
| Temperature 0 | Reduces but does not remove variation in wording | Saved results give identical repeat answers |
| Sessions in memory | Lost on restart; single server | Fine for a local demo |

---

## 12. Glossary

| Term | Meaning |
|---|---|
| Agent | The LLM plus the tools it can call in a loop until it can answer |
| Coverage gap | Part of a study area farther than a set straight-line distance from every mapped facility |
| Dunam (دونم) | 1,000 m² |
| EPSG:4326 / EPSG:32636 | Longitude/latitude (storage, display) / UTM zone 36N in metres (measurement) |
| Locality (تجمع) | A PCBS statistical locality: city, town, village or refugee camp |
| MCP | Model Context Protocol: a standard way to expose tools to an LLM application |
| PCBS code | The Palestinian Central Bureau of Statistics identifier of a locality |
| pgRouting | PostgreSQL extension for shortest / fastest path on a road network |
| RAG | Retrieval-augmented generation: search documents, then answer from the passages found |
| RRF | Reciprocal-rank fusion: merges the vector and keyword search rankings |
| Study area (منطقة الدراسة) | The area an analysis runs on: a locality, a clicked point with a radius, or a drawn polygon |
| Saved result (⚡) | An answer reused from the answer cache instead of running the tools again |


# Build prompt — PalGIS Assistant: new React UI

## 1. Your role and how to work

You are a senior frontend engineer and product designer. Rebuild the PalGIS Assistant web UI in
`frontend/` into a polished, comprehensive, professional GIS decision-support interface. The
current UI works but looks like a basic prototype (see Section 3).

Before writing any code:
1. Read `CLAUDE.md`, `README.md`, `backend/main.py`, `backend/report.py`, `frontend/src/types.ts`,
   `frontend/src/api.ts`, `frontend/src/i18n.ts` and every file in `frontend/src/components/`.
2. Run the app (`docker compose up --build`, then http://localhost:8000) and click through every page.
3. Write a short plan: the component tree, the new libraries and why, and any backend change you
   need. **Stop and show me the plan before building.**

Then work in the phases in Section 10. After each phase, stop and report: what you built, how to
see it, screenshots if you can take them, and any assumptions. If something here is unclear or
conflicts with the existing code, say so and propose the simplest option. Do not silently invent
behaviour.

The team is three university students who must understand and present this code. Prefer clear,
well-named components and plain hooks over clever abstractions. Comment anything non-obvious.

---

## 2. Project context (do not change these)

- **Backend:** FastAPI in `backend/main.py`, served on port 8000. It also serves the built React app.
  Every request sends an `X-Session-Id` header (a random id the browser keeps).
  Endpoints: `GET /api/meta`, `GET /api/state`, `POST /api/ask`, `POST /api/area/locality|point|polygon|radius`,
  `POST /api/clear`, `POST /api/report`, `GET /api/report?lang=`, `GET /api/documents`, `GET /api/passage`, `GET /api/health`.
- **Keep the API contract.** Reuse the existing request and response shapes. You may add small,
  backward-compatible backend changes only if the UI truly needs them (for example a streaming
  endpoint or an extra field). List each one in your plan, and keep the existing tests passing.
- **Data rules the UI must respect** (from `CLAUDE.md`):
    - Never show SAMPLE PCBS data as official. Keep a clear but tasteful sample-data warning
      everywhere figures appear (header badge, report, stat cards).
    - OSM facilities are always "mapped facilities" (المرافق المسجّلة على الخريطة) that may be incomplete.
    - Every figure shows its source, year and type (census / projection / governorate-level).
    - Document answers show citations (title, page, article), and the user can open the full page text.
    - "© OpenStreetMap contributors" is always visible on the map and in the report.
    - The UI never crashes. Server down, rate limit (429), timeout and network errors all show a clear
      message in the current language, and the rest of the app keeps working.
- **Languages:** Arabic (default, right-to-left) and English (left-to-right), switchable at any time.
  Arabic is the primary audience. Design it RTL-first, then check LTR.
- **Pilot scope:** Ramallah and Al-Bireh only. Facility types: schools, health, pharmacies, parks/playgrounds.
  Do not add features outside the existing scope (no accounts, no data editing, no routing).

---

## 3. Problems in the current UI (fix all of them)

From the current screens:
1. Generic look: plain white cards, default spacing, weak typography and hierarchy; it reads as a demo.
2. The answer text shows raw model citation markers like `【locality_report】`. Strip any
   `【…】` / `[tool_name]` markers before rendering. Better still, turn tool references into small
   "source" chips linked to the tool log.
3. Answers are walls of text. Key numbers are not visually separated from the explanation.
4. The map, the table and the answer are not linked: clicking a table row or a facility in the
   answer does nothing on the map, and the reverse.
5. The table under the map is long and unstructured: no search, no filter by type, no sorting
   indicators, no paging, and there are duplicate-looking names.
6. The report page is an iframe-like block with a long scroll, small type, and a list of
   "184 more facilities" text. The map and chart in the report are static images with weak styling.
7. The study area is only a small caption line. The user cannot easily see or change what area,
   radius or drawn polygon is active.
8. The "Send" button looks disabled. There is no keyboard hint, no "thinking" state showing which
   tools are running, and no way to stop or retry.
9. The tool log («كيف حصلنا على هذه النتيجة؟») is a plain table. It is the project's core
   transparency feature and deserves a clear, readable timeline.
10. The legend covers part of the map. Layer visibility is only in the sidebar, far from the map.
11. No real empty states, loading skeletons, or error states. Server status is hidden in a collapsed panel.
12. It does not work well on narrow screens (laptops at 1280 px, tablets).

---

## 4. Design direction

- **Feel:** a modern, calm, trustworthy government/GIS analytics tool. Think of a clean planning
  dashboard: generous whitespace, clear hierarchy, restrained colour, data first.
- **Brand palette:** a deep blue primary (keep close to the current `#1f5fbf`), neutral greys,
  and semantic colours used consistently everywhere: schools blue, health red, pharmacies green,
  parks dark green, coverage gap red, served area translucent green, warnings amber.
  All text meets WCAG AA contrast.
- **Typography:** an Arabic-first font pair, for example IBM Plex Sans Arabic or Noto Kufi Arabic for
  headings and Noto Naskh Arabic or IBM Plex Sans Arabic for body, with Latin fallbacks. Self-host the
  fonts (from npm `@fontsource/...`), so the app does not depend on Google Fonts at runtime. Use
  tabular figures for numbers.
- **Numbers:** format with `Intl.NumberFormat` for the current locale (`ar-PS` or `en`). Let the
  team choose Arabic-Indic (٤٧٬٠٢١) or Western digits in Arabic mode with a single setting;
  default to Western digits.
- Light theme first. A dark theme is a nice-to-have (Phase 6), not required.

### Suggested stack additions (justify in your plan; change if you have a better simple option)
- **Tailwind CSS v4** with logical properties (`ms-`, `me-`, `ps-`, `pe-`, `start-`, `end-`), so RTL
  and LTR work without duplicate styles.
- **shadcn/ui** (Radix primitives) for accessible dialogs, sheets, tabs, tooltips, dropdowns, toasts,
  command palette. Copy only the components you use.
- **lucide-react** for icons.
- **TanStack Query** for server state (meta, state, documents), with retries and loading/error states.
- **TanStack Table** for the data table (sorting, filtering, paging, column visibility).
- Keep **react-leaflet**, **leaflet-geoman** and **Recharts** unless you have a strong reason to switch.
- **Vitest + React Testing Library** for unit tests, and **Playwright** for one end-to-end smoke test.

---

## 5. Layout

### App shell
- **Top bar:** logo and name, a page switcher (Assistant · Report · Documents), the active study area
  as a clickable chip (opens the study-area panel), a sample-data badge (amber, with a tooltip
  explaining), a server-status indicator (green/amber/red dot with a popover listing each MCP server,
  the database and the Groq model), and the language toggle.
- **Assistant page, desktop (≥ 1280 px):** three regions. The chat panel is on the start side
  (right in Arabic), about 420–480 px wide and resizable. The map fills the rest. A results drawer
  sits at the bottom of the map area and can be collapsed, half-open or full-height.
- **Tablet and laptop (768–1279 px):** chat and map side by side with a narrower chat; results
  drawer as tabs.
- **Narrow (< 768 px):** tabs or a segmented control for Chat / Map / Results; the composer stays
  fixed at the bottom.
- The left sidebar from the current UI goes away. Its controls move to where they are used:
  locality, radius and drawing go to the study-area panel; facility types go to the map layer control;
  report and clear go to the chat header.

---

## 6. Features by area

### 6.1 Study-area panel (a popover or side sheet)
- Three modes, as a segmented control: **Locality** (searchable combobox of localities with Arabic
  and English names and governorate), **Point + radius** (instructions, current coordinates, radius
  slider with number input, 50–5000 m), **Draw area** (start drawing, clear, area in dunams).
- Show the boundary source and an "approximate boundary" badge when it applies.
- Changing the area calls the existing `/api/area/*` endpoints and updates the map immediately.

### 6.2 Chat
- Message bubbles with clear user vs. assistant styling, timestamps and the model used.
- Assistant answers render Markdown safely (no raw HTML). Strip raw citation markers (Section 3.2).
- **Key figures card:** when an answer's view includes figures (population, counts, rates, gap %),
  show them as compact stat chips above or below the text, each with its source and year in a tooltip.
- **Citations ("المصادر"):** compact chips with title, page and article. Clicking one opens a side
  sheet with the full page text (from `/api/passage`), the cited passage highlighted, and the source link.
- **"How did we get this result?":** a collapsible vertical timeline. Each step shows an icon per
  server (OSM, PCBS, Docs, ArcGIS, PostGIS/helpers), the tool name in plain language, the inputs,
  a one-line result, and the duration. Show the total time and number of tool calls.
- **Composer:** auto-growing textarea, Enter to send, Shift+Enter for a new line, a clearly
  enabled Send button, a character limit hint, and a "Stop" button while waiting (cancel the
  request on the client).
- **Waiting state:** a typing indicator with rotating friendly status lines ("reading the population
  tables…", "finding mapped health facilities…"). If you add a streaming endpoint (see Phase 5),
  show the real tool calls live as they happen.
- **Message actions:** copy answer, retry, "show on map" (re-applies that answer's layers), and
  "open report" when `has_report` is true.
- **Notices** (rate limit / fallback model / source unavailable) as inline callouts, not plain text.
- **Example questions** on first load: a grid of cards grouped by Facilities, Statistics,
  Combined analysis and Rules documents, each with an icon. Clicking one sends it. Questions that
  need a point say so and switch the map to point mode.
- **Follow-up suggestion chips** after an answer (e.g. «غيّر المسافة إلى 800 متر», «قارن مع البيرة»,
  «أعطني تقريراً»), chosen from simple rules on the last tools used. No extra LLM calls.

### 6.3 Map
- Basemap switcher: OSM standard, a light/grey basemap, and satellite if a free no-key source exists
  (otherwise skip satellite and say so). Always keep "© OpenStreetMap contributors".
- Layers: study area (outline), served area (translucent green), coverage gap (red, hatched or
  semi-transparent), facility markers by type. A compact, collapsible **layer and legend control** on
  the map with toggles and counts per layer, which replaces the sidebar checkboxes.
- **Markers:** custom SVG pins per facility type (not default Leaflet icons). Cluster markers when
  zoomed out (`react-leaflet-cluster` or similar). Hover shows the name; click opens a styled popup:
  name (Arabic and English when available), type, distance, and the OSM id as a link to openstreetmap.org.
- **Linking:** hovering or selecting a table row highlights and pans to the marker; clicking a marker
  highlights its table row. Facilities named in an answer can be clicked to fly to them.
- Click to set a point (with a crosshair cursor in point mode), draw polygons with geoman, a radius
  circle preview, a scale bar, zoom-to-study-area and zoom-to-results buttons, and a full-screen toggle.
- Fit bounds to the new results after every answer, with a smooth animation.
- Gap layer tooltip: gap area in dunams and % of the study area, and the distance used.

### 6.4 Results drawer (bottom of the map)
Tabs, each with a count badge:
- **Facilities:** TanStack Table with search, type filter chips, sortable columns (name, type,
  category, distance), paging or virtual scrolling, column visibility, CSV export with an Arabic-safe
  BOM, and row ↔ marker linking. Mark facilities with no name as "unnamed" (بدون اسم) in muted text.
- **Statistics:** PCBS figures as cards or a table with value, unit, year, type badge
  (census / projection / governorate), and source link.
- **Chart:** the Recharts chart for the current view (population trend line, per-1,000 comparison
  bars, population-change bars). Arabic-aware axes and tooltips, locale number formatting,
  semantic colours, a title, a source note, and a "download PNG" button.
- **Comparison:** when two localities are compared, a side-by-side card layout with the
  difference highlighted.

### 6.5 Report page
Rebuild the report as a real React page using the same data the backend uses (add a JSON
endpoint such as `GET /api/report/data` if one does not exist; keep the existing HTML endpoint working).
- An A4-proportioned "paper" layout centred on a grey background, with a toolbar on top:
  language, download HTML, print / save as PDF.
- Content: title, locality, governorate, date. A sample-data banner when it applies. A row of stat
  cards (population and type, change %, counts and per-1,000 rates by type, health gap %). A live
  interactive map (non-draggable) with the gap and facilities. The population chart.
  Up to 3 preliminary recommendations, each tied to its figure. A facilities summary by type (counts),
  with the full list collapsed or on a second page. The "Data sources and limitations" box.
- **Print CSS:** `@page A4`, hide the toolbar and app chrome, avoid breaking cards across pages,
  keep the map and chart readable in print. The one-page summary must fit on page 1.
- Empty state when there is no report yet: explain how to make one, with a button.

### 6.6 Documents page
- Cards or a table of indexed documents: title, issuer, year, type badge, scope, page count, link.
- The indexing report: flagged scanned pages and skipped files, as warning badges.
- A search box that calls the existing search through the agent, or a direct endpoint if you add one,
  showing passages with title, page and article.
- An empty state explaining how to add PDFs (`docs_server/documents/` + `catalogue.csv`).

### 6.7 System states (all pages)
- Loading skeletons for meta, state and documents.
- Error boundaries per region (map, chat, results), so one failure does not blank the app.
- Toasts for transient events (area changed, report ready, CSV downloaded).
- A clear banner when the backend or database is unreachable (503), with a retry button.
- Rate-limit (429) and fallback-model notices shown in the chat as callouts.

---

## 7. RTL and internationalisation

- Put every user-facing string in `frontend/src/i18n.ts` (or split it into `locales/ar.ts` and
  `locales/en.ts`). No hard-coded strings in components.
- Set `dir` and `lang` on `<html>` when the language changes. Use logical CSS properties only.
- Mirror direction-dependent icons (arrows, chevrons, drawer handles) in RTL. Do not mirror the map,
  charts' time axes, or numbers.
- Charts: in Arabic, keep time axes reading left-to-right (2017 → 2026) but use Arabic labels.
- Test every page in both languages at 1440 px, 1280 px, 768 px and 390 px wide.

---

## 8. Accessibility and quality

- Keyboard navigation for everything (composer, chips, table, dialogs, layer control). Visible focus rings.
- ARIA labels on icon buttons, `aria-live="polite"` for new answers and status messages.
- Respect `prefers-reduced-motion`.
- Colour is never the only signal: facility types also differ by icon shape.
- Performance: lazy-load the report and documents pages, memoise heavy map layers, and keep the
  initial JS bundle reasonable (report the size after `vite build`).
- TypeScript strict mode, no `any` in new code, ESLint with the React hooks rules.

---

## 9. Structure (suggested)

```
frontend/src/
  app/            App shell, router (react-router or a simple state switch), providers
  api/            api client (keep X-Session-Id handling), TanStack Query hooks
  components/ui/  shadcn/ui primitives you actually use
  features/
    chat/         ChatPanel, MessageList, Message, Composer, Citations, ToolTimeline, ExampleQuestions
    map/          MapView, LayerControl, FacilityMarker, StudyAreaLayer, GapLayer, DrawControls
    study-area/   StudyAreaPanel
    results/      ResultsDrawer, FacilitiesTable, StatsPanel, ChartPanel, ComparisonPanel
    report/       ReportPage, ReportPaper, print.css
    documents/    DocumentsPage, PassageSheet
    system/       StatusIndicator, SampleBadge, ErrorStates, Toasts
  i18n/           ar.ts, en.ts, useT()
  lib/            formatters (numbers, distances, dunams), stripCitationMarkers, colours
  types.ts
```

---

## 10. Phases (stop and report after each)

| Phase | Deliverable | Done when |
|---|---|---|
| 1. Plan | Component tree, libraries, backend changes (if any), screenshots of the current UI | I approve the plan |
| 2. Foundation | Tailwind + shadcn/ui set up, fonts, design tokens, i18n structure, app shell with top bar, page switching, language toggle, status indicator, sample badge | Both languages render the shell correctly at all four widths |
| 3. Chat + study area | Chat panel, composer, example questions, message rendering with marker stripping, citations sheet, tool timeline, notices, follow-up chips, study-area panel | The demo questions work from the new chat |
| 4. Map + results | New map with custom markers, clustering, layer/legend control, basemaps, linking, results drawer with table, stats, chart, comparison | Map ↔ table linking works; CSV export opens correctly in Excel with Arabic |
| 5. Report + documents | React report page with print CSS, documents page, optional streaming of tool calls (only if simple; propose it first) | The Ramallah report prints on A4 with the summary on page 1 |
| 6. Polish + tests | Loading/empty/error states everywhere, accessibility pass, optional dark theme, Vitest tests for formatters, marker stripping, i18n and key components, one Playwright smoke test of the demo scenario | `npm run build` succeeds, tests pass, `docker compose up --build` serves the new UI |

---

## 11. Acceptance: the demo scenario must work end to end, in Arabic and English

1. Ask «أعطني تقريراً عن رام الله، وحدد المناطق التي تبعد أكثر من كيلومتر عن أقرب مركز صحي».
   See a short answer with key-figure chips, mapped health facilities, green served areas and red gaps,
   the facilities table, the 2026 projected population with source, and no raw `【…】` markers.
2. Type «غيّر المسافة إلى 800 متر» (or click the suggestion chip). The gap updates without asking for the place.
3. Type «قارن مع البيرة». Get the comparison panel and chart.
4. Ask «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟». Get an answer with citation chips; open the cited page.
5. Open the report. It looks professional on screen and prints on A4.
6. Stop the OSM server (set `"enabled": false` in `mcp_servers.json` and restart). The app shows a clear
   "OpenStreetMap source unavailable" message, and statistics questions still work.

---

## 12. Do not

- Do not change the agent, MCP servers, prompts or geometry logic, except small backward-compatible
  API additions you listed in the plan and I approved.
- Do not remove the sample-data warnings, the OSM attribution, the citations or the tool log.
- Do not add external services that need API keys, analytics or tracking.
- Do not load fonts, map libraries or icons from CDNs at runtime if an npm package exists
  (map tiles from OSM are fine).
- Do not hard-code text in components; all text goes through i18n.
- Do not write long, abstract code. Three students must be able to explain every component.


# PalGIS Assistant – User guide

For planners and anyone using the app. No GIS knowledge is needed.
To install and start the app, see [setup_guide.md](setup_guide.md) (one command: `docker compose up --build`).

## 1. First steps

1. Open <http://localhost:8000>.
2. Choose the language with the **English / العربية** button at the top. It changes the interface, the answers and
   the reports. You can also simply ask in either language: the answer follows the language of the question.
3. Type a question in the chat box («اكتب سؤالك هنا…» / "Type your question here…") and press **Send / إرسال**.

Try: «كم عدد المدارس في نابلس؟» or "Show the areas in Ramallah more than 1 km from the nearest health centre".

## 2. The screen

| Part | What it does |
|---|---|
| **Study area** panel (منطقة الدراسة) | Search and choose a locality, set the radius around a clicked point, choose facility types for the map |
| **Map** (الخريطة) | Shows the study area, facilities, coverage gaps (red), buildings, roads and routes. A legend explains the colours |
| **Chat** (المحادثة) | Your questions and the answers, with sources and the steps taken |
| **Table and chart** | The numbers behind the answer; **⬇️ Download the table (CSV)** |
| **Pages**: Assistant · Report · Documents | The locality report page and the list of indexed regulations |
| **System status** dot | Green = all services running. Click it to see each data source and the language model |

## 3. Choosing where to ask about

You can name the place in the question («في جنين»), or set the study area on the map first:

| Study area | How |
|---|---|
| A locality | Name it in the question, or search for it in the Study area panel |
| A point with a radius | Click the map, then set the radius (50–5,000 m). Useful for "nearest" questions |
| Your own area | Use the drawing tools (top-left of the map) to draw a polygon or rectangle |
| Route points | Click **🧭 Route between two points**, click A then B, then **Find the fastest route** |

About two thirds of localities have no outline in OpenStreetMap. For them the study area is a **2 km circle around
the locality centre**, marked "approximate".

## 4. What you can ask

| Topic | Examples |
|---|---|
| Facilities (schools, health, pharmacies, parks) | «ما هي الصيدليات في البيرة؟» · "How many schools are in Tubas?" |
| Nearest facility | (click a point) «ما أقرب مركز صحي إلى هذه النقطة؟» |
| Coverage gaps / where to build | «حدد المناطق في الخليل التي تبعد أكثر من كيلومتر عن أقرب مركز صحي» · «أين أفضل مكان لبناء مدرسة في جنين؟» · then «غيّر المسافة إلى 800 متر» |
| Population (PCBS) | "Population of Bethlehem in 2026" · «كيف تغيّر عدد سكان نابلس بين 2017 و2026؟» |
| Comparisons and rates | «قارن عدد الصيدليات لكل 1000 نسمة بين رام الله ونابلس» |
| Buildings and roads | «كم عدد المباني في البيرة؟» · «كم مبنى يقع ضمن 100 م من شارع الإرسال؟» |
| Fastest route | "Fastest route from Nablus to Ramallah" · «أقصر وقت من هذه النقطة إلى أقرب مستشفى» |
| Rules and regulations | «ما هي نسبة البناء المسموحة في منطقة سكن ب؟» · "What are the parking requirements for a shop?" |
| Report | «أعطني تقريراً عن قلقيلية» |

Follow-up questions work: the assistant remembers the last 4 questions and answers.
If a place name is ambiguous (two villages with the same name), the assistant asks which one you mean.

## 5. Reading an answer

- **The answer** gives the numbers with their units, year and source.
- **📚 Sources** (المصادر): for rules questions, the document title, page and article. Click to read the page.
- **How did we get this result?** (كيف حصلنا على هذه النتيجة؟): every step, its inputs, a short result, the time
  taken, and **Why?** (لماذا؟): the reason the step was needed.
- **⚡ Saved result** (نتيجة محفوظة): the same question, or one with the same meaning, was answered in the last 7 days,
  so the saved answer is shown at once. Click **Recompute** (إعادة الحساب) to work it out again with the latest data.
- **⏳ notice**: the main language model was busy, so a smaller backup model answered.

## 6. Reports

| Report | How to get it | Content |
|---|---|---|
| **Answer report** | The 📄 link under any answer: "Report of this answer (print or save)" | Question, AI-written summary and findings, map, table, chart, up to 3 recommendations, steps with reasons, sources, data notes |
| **Locality report** | Ask «أعطني تقريراً عن …», or click **📄 Report** in the Study area panel | Population trend, facility counts and rates, health coverage gap, map, chart, recommendations |

Use **🖨️ Print / save as PDF** on the report page. **✨ Rewrite with AI** writes a new text. Any number in the AI
text that does not come from the data is removed automatically.

## 7. Good to know (limits)

- **"Mapped facilities"**: facilities come from OpenStreetMap. If something is not found, it may exist but not be
  mapped. Data in Gaza may not reflect the current situation.
- **Population** figures are PCBS projections (2017–2026); Gaza figures are pre-war projections. Census 2017
  details are available for Ramallah & Al-Bireh only.
- **Distances** for gaps and "nearest" are straight-line distances.
- **"Best place to build"** answers show the areas farthest from existing facilities (the coverage gap). They do
  not consider land use, slope, land price, ownership or zoning: use them as a first screening only.
- **Routes** are estimates by car: no traffic, no checkpoints or closures, one-way streets not considered.
  Routes between Gaza and the West Bank are not possible (the road networks are not connected).
- **Not covered**: East Jerusalem (J1), land parcels, walking or public-transport routes, neighbourhoods.
- **Land use** from GeoMOLG master plans is not available yet.
- If you see «⚠️ تم تجاوز حدّ الاستخدام لدى Groq» ("Groq usage limit reached"), wait a minute and ask again.
  Saved answers still work.

## 8. Problems

| You see | Do this |
|---|---|
| "The PalGIS server cannot be reached" | The app is not running: start it with `docker compose up` |
| "The spatial database is not available" | Start the database: `docker compose up -d db` |
| A data source shows "Error" in System status | Other features still work; tell the team (`scripts.check_servers`) |
| The map is grey | Map tiles need an internet connection |
| A wrong or old answer marked ⚡ | Click **Recompute** |
| Start over | **🗑️ Clear the conversation** |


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
| GeoMOLG (optional) | master-plan land use at a point | terms not confirmed (not used) | – | public access unconfirmed; disabled while `GEOMOLG_LANDUSE_URL` is empty |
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


# PalGIS Assistant – Developer guide

For the team and anyone changing the code. Install first: [setup_guide.md](setup_guide.md).
How the parts fit together: [system_design.md](system_design.md). Exact names and values: [reference.md](reference.md).

## 1. Repository layout

```
agent/          the agent, our 10 analysis tools, saved results, tool log + reasons, MCP hub   (Student A)
geo/            PostGIS helpers, routing, Palestine outline, OSM downloads, database tables     (Student A)
arcgis_server/  MCP server: GeoMOLG land use (off)                                             (Student A)
pcbs_server/    MCP server: PCBS statistics + the CSV files                                     (Student B)
docs_server/    MCP server: PDF indexing and hybrid search + the PDFs                           (Student B)
backend/        FastAPI app, sessions, reports                                                 (Student C)
frontend/       React + TypeScript web app                                                     (Student C)
scripts/        start, data loading, checks, evaluation
db/             database image (PostGIS + pgRouting) and seed data
tests/          evaluation questions and results (unit tests live next to each package)
docs/           this documentation
```

**Web app** (`frontend/src/`)

| File | What it does |
|---|---|
| `app/` (`TopBar.tsx`, `useConversation.ts`, …) | Page layout, language switch, conversation state (asks, recompute, errors) |
| `api/index.ts` | All calls to the backend (`/api/...`) with the session id |
| `components/Chat.tsx` | Messages, sources, the steps table with "Why?", ⚡ saved result + Recompute |
| `components/MapView.tsx` | Leaflet map: layers, legend, click a point, drawing tools, route button |
| `components/Sidebar.tsx` | Study area panel: locality search, radius, facility types, Report and Clear buttons |
| `components/DataPanel.tsx` | Table, chart and CSV download |
| `components/ReportPage.tsx`, `DocumentsPage.tsx` | Report page (print, rewrite with AI) and the indexed documents list |
| `features/` | Study-area chip, status indicator, offline / sample / data notices, error boundary |
| `i18n/ar.ts`, `i18n/en.ts`, `names.ts` | Every interface text in both languages; Arabic / English names of data keys |
| `types.ts`, `index.css` | Shared types; colours and fonts |

## 2. Rules every change must keep

These come from the project brief (full list in `CLAUDE.md`).

1. **Simple code.** Short functions, comments, no clever abstractions: every file must be explainable in a demo.
2. **The model never computes numbers.** Distances, areas, rates and percentages come from tools / SQL only.
3. **Measure in EPSG:32636, display in EPSG:4326.** Keep geometry in SQL (PostGIS); no Shapely / GeoPandas.
4. **Never present sample data as real PCBS data.**
5. **Rules answers only from retrieved passages**, with title, page and article. Never invent them.
6. **OSM = "mapped facilities"**: "not found" does not mean "does not exist".
7. **Ask before adding layers or features**; keep out-of-scope items out (parcels, walking routes, accounts, …).
8. **No secrets in code.** `GROQ_API_KEY` only in `.env`.
9. **The app keeps running** if OSM, ArcGIS or Groq fails: a clear message in the user's language, never a crash.
10. **Two languages everywhere**: every UI text in `frontend/src/i18n/ar.ts` and `en.ts`; every fixed backend
    message in both languages; data sent to the app is language-neutral (keys + `name` / `name_en`).

Style: code, comments and docstrings in English; MCP tool docstrings in English with one Arabic example.
Frontend: Tailwind classes with logical sides (`ms-`, `pe-`, `start-`); colours and fonts only in `src/index.css`.

## 3. Everyday workflow

```bash
docker compose up -d --build                 # app + database
# ... change code (the project folder is mounted into the container; restart the app for Python changes)
docker compose restart app
docker compose run --rm app pytest           # must stay green
cd frontend && npm run build && npm run lint # after frontend changes (type check + lint)
docker compose run --rm app python -m scripts.run_eval   # after changing prompts or tools
```

Commit with your own name. Never commit `.env`, `cache/` or `frontend/dist/`.

## 4. Tests

- **Unit tests** (104): `pytest` from the project root. They are offline: a fake LLM, fake OSM data and
  `EMBED_MODEL=fake`. Tests that need geometry take the `postgis` fixture (`conftest.py`) and are skipped if the
  database is not running. `conftest.py` sets `SAVED_RESULTS=0`; cache tests switch it on themselves.
- **Evaluation**: `scripts/run_eval.py` asks the 45 questions in `tests/test_questions.csv` with the real model
  and writes `tests/results.csv` (tools called, answer, time, whether the expected tool was used).
  Target: expected tool used in ≥ 85% (39/45); current 42/45. It empties the answer cache first so every question is
  really worked out (except the `cache` category, which tests saved answers). One run uses a large part of the Groq
  free daily quota: run it once, not in parallel with other work.
- **Numbers**: fill `qgis_expected` in `tests/test_questions.csv` from QGIS (same area, measured in EPSG:32636) and
  compare with `results.csv`.

## 5. How to …

### Add an analysis tool
1. Write the geometry as SQL in `geo/helpers.py` (or `geo/routing.py`), returning GeoJSON dicts and plain numbers.
2. Add an `@tool` function in `agent/tools.py` → `build_local_tools`. Short docstring in English + one Arabic example.
   Log each step with `log(...)`; put map layers / table / chart in `S.view`; return a short JSON summary.
3. Add the step name to `agent/tool_reasons.py` (step name and reason in both languages). `test_reasons.py` fails
   until every logged step has one.
4. If it is slow, wrap the heavy call with `step_cache.run(...)`.
5. Bump `CACHE_VERSION` in `agent/answer_cache.py` if it changes existing answers.
6. Add a unit test (offline) and an evaluation question; run `pytest` and `scripts.run_eval`.

### Add a regulation document
1. Put the PDF in `docs_server/documents/` and add one row to `catalogue.csv` (only catalogued PDFs are indexed).
2. Restart the app (the index is rebuilt when PDFs or the catalogue change) or run `python -m docs_server.build_index`.
3. Check `docs_server/index_report.csv` for scanned pages (no OCR) and fixed reversed-Arabic lines.
4. Run `python -m scripts.calibrate_docs` and set `DOCS_MIN_SIMILARITY` in `.env` if it suggests a new value.
5. If you change the indexing code, bump `build_index.INDEX_VERSION`.

`python -m scripts.download_documents` re-downloads the 5 MoLG regulations (list at the top of the script).

### Update PCBS data / add missing localities
- Run `python -m scripts.prepare_localities` to rebuild `localities.csv`, `population.csv`, `governorates.csv`,
  `enrolment.csv` and the region outlines from the PCBS pages.
- Localities it could not place are in `localities_review.csv`: type their lat / lon there and run it again.
  Never invent coordinates.
- A new PCBS Excel table: save it in `pcbs_server/raw/`, edit the SETTINGS block of `pcbs_server/prepare_data.py`
  (file, sheet, columns) and run `python -m pcbs_server.prepare_data`.
- Changing the CSV files changes the data version, so saved answers are not reused.

### Refresh OpenStreetMap data
- `python -m scripts.load_osm` downloads the Geofabrik extract (~120 MB, kept in `cache/geofabrik/`), saves
  facilities and roads for all of Palestine, buildings for Ramallah & Al-Bireh, builds the routing network and clears
  saved answers. Options: `--buildings <governorate>` (buildings for another governorate before a demo), `--force`
  (download again), `--boundaries` (fetch locality outlines from Nominatim), `--outlines` (take outlines from the extract).
- To start from nothing: `python -m geo.db --clear-cache`.

### Make a new database seed
With the database running, from the project folder:
```bash
docker compose exec -T db pg_dump -U palgis -d palgis --no-owner --no-privileges -t boundaries -t osm_fetch \
  -t facilities -t feature_fetch -t buildings -t roads | gzip -9 > db/seed/20_palgis_osm_cache.sql.gz
```
Keep each file under 50 MB (GitHub refuses files over 100 MB): split into `21_…`, `22_…` if needed.
Test it on an empty database before committing.

### Change the system prompt
Edit `agent/prompts.py` (rules are numbered). The prompt is part of the data version, so saved answers are
invalidated automatically. Run the evaluation afterwards.

### Add an interface text
Add the key to both `frontend/src/i18n/ar.ts` and `en.ts` (the build fails if they differ).

### Update the diagrams
Edit the Mermaid text in `docs/diagrams/*.md`, then export the images with
[mermaid-cli](https://github.com/mermaid-js/mermaid-cli) and the settings in `docs/diagrams/mermaid.json`
(natural size, wider labels). `mmdc` reads Markdown directly and writes one image per diagram:
```bash
npm install @mermaid-js/mermaid-cli           # in any folder outside the project
# optional: use your installed Chrome instead of downloading one
#   PUPPETEER_SKIP_DOWNLOAD=1 before install, and a puppeteer.json with {"executablePath": "<path to chrome>"} (-p puppeteer.json)
npx mmdc -i docs/diagrams/architecture.md -o docs/diagrams/img/architecture.png -c docs/diagrams/mermaid.json -s 2 -b white
```
Rename the outputs (`architecture-1.png`, …) to the names the pages use (`architecture_context.png`, …).
Keep Arabic out of the diagram labels: the image renderer draws mixed Arabic / English in the wrong order.

## 6. Troubleshooting (development)

| Problem | Cause / fix |
|---|---|
| Tests skipped "PostGIS not running" | `docker compose up -d db` |
| Answers come back instantly with ⚡ while testing a change | Saved answers: use Recompute, `SAVED_RESULTS=0`, or `python -m geo.db --clear-cache` |
| "Groq usage limit" all the time | The free daily token quota is used up (200,000 tokens per model); wait, or test with saved answers |
| A route says "network being prepared" | The routing network is built in the background after start (~20 s) |
| An MCP server shows "Error" | `python -m scripts.check_servers`; switch one off with `DISABLE_SERVERS` |
| Old data after pulling a new seed | The seed loads only into an empty volume: run `scripts.load_osm`, or `docker compose down -v` (**deletes the local database**) |

More start-up problems: [setup_guide.md](setup_guide.md#a-with-docker-recommended).


# OSM MCP server: tools and how PalGIS uses them

Server: `jagan-shanmugam/open-streetmap-mcp`, PyPI `osm-mcp-server` **0.1.1**, started as
`osm-mcp-server` (stdio). Tools were listed on first connection (`scripts/check_servers.py` prints them):

| Tool | Arguments | Used by PalGIS? |
|---|---|---|
| `geocode_address` | address | **Yes – place names in route questions** (`fastest_route`; only results inside Palestine are kept; Nominatim limited to Palestine is the fallback). Not for locality boundaries (they need `polygon_geojson=1`, which this tool does not request) |
| `reverse_geocode` | latitude, longitude | No |
| `find_nearby_places` | latitude, longitude, radius, categories, limit | No – nodes only, and it truncates to `limit` before filtering |
| `search_category` | category, min/max latitude/longitude, subcategories | **Yes – all facility lookups** |
| `find_schools_nearby` | latitude, longitude, radius, education_levels | No – also returns kindergartens/universities |
| `get_route_directions` | – | No – routes are computed in our own PostGIS with pgRouting (`geo/routing.py`), on the saved roads, so they work offline and the numbers come from SQL |
| `suggest_meeting_point`, `explore_area`, `analyze_commute`, `find_ev_charging_stations`, `analyze_neighborhood`, `find_parking_facilities` | – | No (out of scope) |

## Mapping our needs to real tools

| Our need | Call |
|---|---|
| Schools | `search_category(category="amenity", subcategories=["school"], bbox)` |
| Health facilities | `search_category("amenity", ["hospital","clinic","doctors"])` + `search_category("healthcare", ["centre"])` |
| Pharmacies | `search_category("amenity", ["pharmacy"])` |
| Parks and playgrounds | `search_category("leisure", ["park","playground"])` |
| Locality polygon | Nominatim directly in `geo/helpers.get_locality_boundary`, then named areas from the Geofabrik extract (`scripts.load_osm --outlines`); saved in `boundaries` |

All four categories are available. **Gap found:** `search_category` asks Overpass for nodes, ways and
relations with `out body`, which returns no coordinates for ways/relations, so it **drops every
facility mapped as an area** (common for schools and parks). We therefore use the allowed fallback
`geo/osm_fallback.py` for ways/relations (`out center bb`), merge with the server's points and
de-duplicate (same name within 100 m, or a point inside an area of the same type).

**Second gap (found 2026-12-04):** overpass-api.de now answers **406 Not Acceptable** to requests
without a User-Agent. osm-mcp-server 0.1.1 sends none and has the overpass-api.de address hard-coded,
so its `search_category` fails every time. Following the ERD's mitigation ("call Overpass from a small
helper"), `agent/osm_data.py` still asks the MCP server first, and when that call fails it takes the
points from `geo/osm_fallback.py` too. The helper sends our own User-Agent and tries several public
Overpass servers in turn (`OVERPASS_URLS` in `.env`; default: overpass-api.de, overpass.private.coffee,
maps.mail.ru), starting with the last one that worked, because the main server is often overloaded
(502 / timeouts). The tool log shows the source of each result («OSM MCP server + Overpass areas»,
«Overpass helper (the OSM MCP server failed)» or «PostGIS cache»). When OSM is switched **off**
(`"enabled": false` or `DISABLE_SERVERS=osm`), there is no fallback: the app says OSM is unavailable
(test question 20).

## Why the model does not call OSM tools directly

The raw OSM results include every OSM tag and can be thousands of tokens, which breaks Groq's
per-minute token limits and would tempt the model to count or measure itself. The agent's
analysis tools (`find_facilities`, `nearest_facilities`, `coverage_gap`, `facility_rates`,
`locality_report` in `agent/tools.py`) call `search_category` through the MCP client, cache the
results in PostGIS (tables `osm_fetch` + `facilities`), do all maths in PostGIS through `geo/helpers.py`,
and return a short summary to the model.
Every call still appears in the tool log.

## Usage policy

Nominatim: own User-Agent, ≤ 1 request/second, results cached (PostGIS table `boundaries`).
Overpass: own User-Agent, results saved in PostGIS (tables `osm_fetch` + `facilities`) and reused for 7 days for
any area inside a saved download; older saved data are used when OpenStreetMap cannot be reached.
`python -m scripts.load_osm` saves facilities and roads for all of Palestine from the Geofabrik extract (run it before a demo). Attribution
"© OpenStreetMap contributors" is always shown on the map and in the report.


# PalGIS Assistant – Reference

Exact facts to look up: tools, API, database, settings, commands and defaults.
For explanations, see the [system design](system_design.md).

Contents: [Tools](#1-tools-the-model-can-call) · [MCP servers](#2-mcp-servers) · [HTTP API](#3-http-api) ·
[Database](#4-database-tables) · [Data files](#5-data-files) · [Settings](#6-settings-env) ·
[Commands](#7-commands) · [Defaults](#8-defaults-and-fixed-values)

---

## 1. Tools the model can call

18 tools in total: 10 written by us, 6 PCBS tools and 2 ArcGIS tools. The ArcGIS tools are offered only when that
server starts. Every tool also takes an optional `reason` (one sentence: why this step is needed).

**Analysis tools** (`agent/tools.py`)

| Tool | Inputs | What it does |
|---|---|---|
| `set_study_area` | `locality_name` | Sets the study area to a locality (OSM outline, or an approximate 2 km circle) |
| `find_facilities` | `facility_type`, `radius_m?` | Lists and counts mapped facilities in the study area, draws them |
| `nearest_facilities` | `facility_type`, `n=3` | The n nearest facilities to the clicked point (or the locality centre), straight-line metres |
| `coverage_gap` | `facility_type?`, `distance_m?` | Parts of the area farther than the distance from every facility: dunams and %, drawn in red |
| `built_up` | `include` = both / buildings / roads | Building count and footprint (dunams, %), road length per class (km) |
| `buildings_near_road` | `distance_m=100`, `road_name?` | Buildings within a distance of a named road (or the route / nearest road) |
| `fastest_route` | `to_place?`, `from_place?`, `to_facility_type?` | Fastest driving route on mapped roads: km, estimated minutes, street list |
| `facility_rates` | `localities[]`, `facility_types?` | Facility counts and facilities per 1,000 residents; compares localities |
| `locality_report` | `locality_name?` | Builds the one-page locality report |
| `search_documents` | `query`, `municipality?`, `doc_type?` | Searches the regulations (calls the docs MCP server); returns cited passages |

`facility_type` is one of `schools`, `health`, `pharmacies`, `parks` (OSM tags in `geo/osm_fallback.py`).

**PCBS tools** (`pcbs_server/server.py`). Each returns `{status: "ok", value, unit, year, data_type, geography,
source_title, source_url}` or `{status: "not_available", reason, suggestion}`.

| Tool | What it does |
|---|---|
| `list_layers` | The layer catalogue (what data exists, coverage, source) |
| `find_locality` | Finds a locality by Arabic or English name; returns several if ambiguous |
| `get_population` | Population of a locality for a year 2017–2026 |
| `population_change` | Change between two years for one or more localities |
| `get_census_indicator` | 2017 census figure (governorate level): `pop_total`, `age_5_9`, `age_10_14`, `age_5_14_share` |
| `get_enrolment` | Basic-stage students per governorate and school year |

**ArcGIS tools** (`arcgis_server/server.py`, off while `GEOMOLG_LANDUSE_URL` is empty): `describe_landuse_layer`,
`landuse_at_point(lat, lon)`.

---

## 2. MCP servers

Configured in `mcp_servers.json`, started once by `agent/mcp_hub.py` (stdio). A server that fails to start, or does
not answer within 20 s, is marked unavailable. To switch a server off, set `"enabled": false` in `mcp_servers.json`
(e.g. to demo the "OSM unavailable" case) or use `DISABLE_SERVERS=osm,arcgis`.

| Server | Code | Tools | Given to the model |
|---|---|---|---|
| `osm` | PyPI `osm-mcp-server` 0.1.1 (not ours, see [osm_tools.md](osm_tools.md)) | `search_category` and others | No – used inside our tools |
| `pcbs` | `pcbs_server/` | 6 (above) | Yes, all |
| `docs` | `docs_server/` | `list_documents`, `search_documents`, `get_passage` | Through our `search_documents` wrapper |
| `arcgis` | `arcgis_server/` | 2 (above) | Yes, when running |

---

## 3. HTTP API

Base URL `http://localhost:8000`. Interactive documentation: `/docs`. Calls about a conversation (marked ●) need
the header `X-Session-Id: <uuid>`; the web app creates one per browser. `health`, `status`, `meta`, `documents` and
`passage` do not.

| Method | Path | Body / query | Purpose |
|---|---|---|---|
| GET | `/api/health` | – | `ok` (Docker health check) |
| GET | `/api/status` | – | Status of each MCP server, PostGIS and the Groq models |
| GET | `/api/meta` | – | Localities, facility types, server status, models |
| GET | `/api/state` ● | – | Current conversation: study area, map layers, table, chart, messages |
| POST | `/api/ask` ● | `{question, language, refresh}` | Ask a question; `refresh: true` = recompute instead of using a saved answer |
| POST | `/api/area/locality` ● | `{pcbs_code}` | Study area = a locality |
| POST | `/api/area/point` ● | `{lat, lon, radius_m?}` (50–5,000 m) | Study area = a clicked point with a radius |
| POST | `/api/area/polygon` ● | `{geometry}` | Study area = a polygon drawn on the map |
| POST | `/api/area/radius` ● | `{radius_m}` | Change the radius around the clicked point |
| POST | `/api/route/points` ● | `{start: [lat, lon], end: [lat, lon]}` | Remember route points A and B (`null` removes one) |
| POST | `/api/clear` ● | – | Clear the conversation: study area, messages, answer reports |
| POST | `/api/report` ● | `{language}` | Build the one-page report for the current locality |
| GET | `/api/report` ● | `lang` | Locality report page (HTML) |
| GET | `/api/report/answer/{id}` ● | `lang`, `ai=true`, `refresh=false` | Report of one answer (HTML); `ai=false` = data only, `refresh=true` = rewrite the text |
| GET | `/api/documents` | – | Indexed documents and the indexing report |
| GET | `/api/passage` | `doc_id`, `page` | Full text of one page (for citations) |

The exact request bodies are in `/docs` (generated from `backend/main.py`).

---

## 4. Database tables

PostgreSQL 17 + PostGIS 3.6 + pgRouting, database `palgis` (`geo/db.py` creates the tables). Open them in QGIS at
`localhost:5433`, user / password `palgis`.

| Table | Content | Rows now |
|---|---|---|
| `regions` | West Bank and Gaza outlines (`PS-WB`, `PS-GZ`) and 16 governorates | 18 |
| `boundaries` | Locality outlines (OSM) or approximate 2 km circles (`approximate = true`) | 459 (149 outlines) |
| `osm_fetch`, `facilities`, view `facilities_latest` | Facility downloads and points | schools 1,978 · health 801 · pharmacies 986 · parks 2,622 |
| `feature_fetch`, `roads`, `buildings` | Road and building downloads | 78,074 roads · 27,265 buildings (Ramallah & Al-Bireh) |
| `road_edges`, `road_nodes` | Routing network: roads cut at junctions, with length and time cost | 842,632 edges |
| `answer_cache` | Saved answers (key, data version, meaning, result, session changes, hits) | – |
| `step_cache` | Saved heavy steps | – |

The seed (`db/seed/*.sql.gz`) holds `boundaries`, `osm_fetch`, `facilities`, `feature_fetch`, `buildings` and `roads`. `regions` is loaded from `geo/data/palestine_regions.geojson` and the routing network is built by the app on start; the two cache tables start empty.

---

## 5. Data files

| File | Content |
|---|---|
| `pcbs_server/data/localities.csv` | 463 localities: PCBS code, Arabic / English name, other spellings, governorate, type, lat / lon |
| `pcbs_server/data/population.csv` | Population per locality, 2017–2026 (PCBS projections) |
| `pcbs_server/data/governorates.csv` | The 16 governorates |
| `pcbs_server/data/census_2017.csv` | Census 2017 indicators (Ramallah & Al-Bireh governorate) |
| `pcbs_server/data/enrolment.csv` | Basic-stage students per governorate |
| `pcbs_server/data/layer_catalogue.csv` | What each data layer is, its coverage and source |
| `pcbs_server/data/localities_review.csv` | 68 localities that could not be placed automatically (fill lat / lon to add them) |
| `geo/data/palestine_regions.geojson` | Governorate and region outlines |
| `docs_server/documents/catalogue.csv` + PDFs | The 6 indexed documents (5 MoLG regulations + Ramallah permit leaflet) |
| `tests/test_questions.csv`, `tests/results.csv` | The 45 evaluation questions and the latest results |

Where each dataset comes from, and its licence: [data_sources.md](data_sources.md).

---

## 6. Settings (`.env`)

Copy `.env.example` to `.env`. Only `GROQ_API_KEY` is required.

| Variable | Default | Meaning |
|---|---|---|
| `GROQ_API_KEY` | – | Groq key (keep it out of git) |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Main model (Groq retires models: `scripts.check_servers` tells you if one is gone) |
| `GROQ_FALLBACK_MODEL` | `openai/gpt-oss-20b` | Used once when the main model is rate-limited |
| `GROQ_CACHE_MODEL` | `openai/gpt-oss-20b` | Turns a question into its "meaning" for saved answers |
| `GROQ_REPORT_MODEL` | `qwen/qwen3.8-27b` | Writes answer reports and reads the map image, so it must accept images (`gpt-oss` cannot). If it fails, `GROQ_MODEL` writes the text without the image; then data only |
| `EMBED_MODEL` | `intfloat/multilingual-e5-base` | Embedding model for document search (`fake` in tests) |
| `DOCS_MIN_SIMILARITY` | `0.80` | Minimum similarity for a passage to count (calibrate with `scripts.calibrate_docs`) |
| `DATABASE_URL` | Docker sets it | `postgresql://palgis:palgis@localhost:5433/palgis` when running without Docker |
| `OVERPASS_URLS` | 3 public servers | Overpass servers for on-demand downloads, tried in order |
| `GEOFABRIK_URL` | Geofabrik "Israel and Palestine" extract | Source of the bulk OSM load |
| `SAVED_RESULTS` | `1` | `0` turns the answer and step caches off |
| `DISABLE_SERVERS` | empty | Comma-separated MCP servers to switch off |
| `GEOMOLG_LANDUSE_URL` | empty (in `mcp_servers.json` → `arcgis.env`) | ArcGIS land-use layer URL (`https://…/arcgis/rest/services/…/MapServer/0`); empty = off |
| `DOCS_INDEX_DIR`, `FRONTEND_DIST` | project folders | Where the search index and the built web app are |

---

## 7. Commands

Run from the project folder. With Docker, prefix Python commands with `docker compose run --rm app`.

| Task | Command |
|---|---|
| Start everything | `docker compose up --build` → <http://localhost:8000> |
| Stop | `Ctrl+C` or `docker compose down` (never `down -v` unless you want to delete the database) |
| Unit tests (offline) | `pytest` |
| Check servers, PostGIS and Groq models | `python -m scripts.check_servers` |
| Evaluation (45 questions → `tests/results.csv`) | `python -m scripts.run_eval` (`--only N1 N2`, `--model …`) |
| Ask from the command line | `python -m agent.cli "كم عدد الصيدليات في البيرة؟"` |
| Database status / clear saved OSM data and results | `python -m geo.db` / `python -m geo.db --clear-cache` |
| Load OSM facilities, roads, routing network (Geofabrik) | `python -m scripts.load_osm` (`--force`, `--buildings <governorate>`, `--boundaries`, `--outlines`) |
| Rebuild the PCBS locality files | `python -m scripts.prepare_localities` |
| Convert PCBS Excel to CSV | `python -m pcbs_server.prepare_data` |
| Download the MoLG PDFs and index them | `python -m scripts.download_documents` (`--force`, `--no-index`) |
| Rebuild the document index | `python -m docs_server.build_index` |
| Pick `DOCS_MIN_SIMILARITY` | `python -m scripts.calibrate_docs` |
| Web app development server | `cd frontend && npm run dev` → <http://localhost:5173> |
| Type check + build / lint the web app | `npm run build` / `npm run lint` |

---

## 8. Defaults and fixed values

| Item | Value |
|---|---|
| Coverage-gap distance | health 1,000 m · schools, pharmacies, parks 500 m (straight line) |
| Population year | 2026 (latest PCBS projection) |
| Fallback locality boundary | 2 km circle around the PCBS centre, labelled approximate |
| Measurement CRS / display CRS | EPSG:32636 / EPSG:4326 · 1 dunam = 1,000 m² |
| Model settings | temperature 0, max 6 tool calls per question, last 4 turns of history |
| MCP call timeout | 20 s |
| Saved results and OSM downloads | kept 7 days |
| Sessions | in memory, forgotten after 12 hours unused |
| Route speeds (km/h) | motorway 90 · trunk 70 · primary 55 · secondary 45 · tertiary 35 · unclassified 30 · residential 25 · service 15 · living street 10 · other 25 |


# Setup guide

## A. With Docker (recommended)

1. Install Docker Desktop (Windows/Mac) or Docker Engine + compose plugin (Linux).
   On Windows, Docker Desktop must be running (whale icon in the tray).
2. In the project folder: copy `.env.example` to `.env` and put your Groq key in it.
3. `docker compose up --build` → open <http://localhost:8000> (API documentation at `/docs`).
   This starts the PostGIS database (`db`) and the app (`app`); the app waits until the database is ready.
4. Optional, once: download and index the regulation PDFs:
   `docker compose run --rm app python -m scripts.download_documents`

Troubleshooting

| Symptom | Fix |
|---|---|
| `port is already allocated` | another app uses 8000: change `"8000:8000"` to `"8080:8000"` in `docker-compose.yml` and open :8080. If it is the database port 5433, change `"127.0.0.1:5433:5432"` to another free host port (and `DATABASE_URL` in `.env` if you run without Docker) |
| "PostGIS is not reachable" / «قاعدة البيانات المكانية غير متاحة» | the `db` container is not running: `docker compose up -d db`, then check with `docker compose run --rm app python -m geo.db` |
| Answer says GROQ_API_KEY is missing | create `.env` (not `.env.example`) and restart: `docker compose up` |
| "Groq rate limit" message | Groq's free tier allows about 8,000 tokens per minute and 200,000 tokens per day per model. The app retries 3 times, then switches once to the fallback model. A per-minute limit clears in a minute; a used-up daily quota resets the next day (saved ⚡ answers still work) |
| Map is grey | the browser needs internet for map tiles and the Leaflet library |
| `osm: error` in "حالة الخوادم" | the OSM server could not start; other features still work. Run `scripts.check_servers` |
| Building questions outside Ramallah & Al-Bireh are slow the first time | buildings there are downloaded on demand from public Overpass and then saved for 7 days. Preload a governorate with `scripts.load_osm --buildings <governorate>` and ask the demo questions once before the demo |
| Ran an older version before: no data outside Ramallah, or no routes | the seed is loaded only into an EMPTY database volume, so your old one was kept. Either `docker compose run --rm app python -m scripts.load_osm` (downloads the OSM extract, a few minutes), or `docker compose down -v` then `docker compose up --build` (**deletes your local database**, which only holds downloaded map data and saved answers) |
| Need to reset cached OSM data | `docker compose run --rm app python -m geo.db --clear-cache` (or delete everything, database included: `docker compose down -v`) |

## B. Without Docker (Windows or Linux)

Requires **Python 3.13** (the OSM MCP server needs ≥ 3.13), **Node.js 22+** (to build the React app)
and the PostGIS database. The easiest way is
to run only the database in Docker: `docker compose up -d db` (it listens on `localhost:5433`).
`DATABASE_URL` in `.env` already points there.

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate        Linux/Mac:  source .venv/bin/activate
pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
copy .env.example .env     # Linux: cp .env.example .env   – then add your key
cd frontend && npm install && npm run build && cd ..   # builds frontend/dist, served by the backend
python scripts/start.py    # backend + app on http://localhost:8000
```
While changing the interface, use `cd frontend && npm run dev` instead (http://localhost:5173, live reload).

Run tests with `pytest`. Run every other script with `python -m scripts.<name>` from the project folder.

## C. Looking at the data in QGIS

*Layer → Add Layer → Add PostGIS Layers → New*: host `localhost`, port `5433`, database `palgis`,
user `palgis`, password `palgis`. Add `boundaries` (locality polygons), `facilities_latest`
(mapped facilities), `buildings`, `roads` and `road_edges` (the routing network). Use QGIS's *Measure line* tool to
check distances from the app (ERD N3); measure areas in EPSG:32636 (set the project CRS to WGS 84 / UTM zone 36N).

## D. Testing a custom MCP server with MCP Inspector

```bash
npx @modelcontextprotocol/inspector python -m pcbs_server.server
npx @modelcontextprotocol/inspector python -m docs_server.server
```
(Run from the project folder, with the virtual environment active. Needs Node.js.)

## E. Demo checklist

1. No yellow SAMPLE banner (all PCBS rows are official).
2. `scripts.check_servers` passes.
3. The seeded database already has the OSM data. For buildings in another governorate run
   `docker compose run --rm app python -m scripts.load_osm --buildings <governorate>`. Then ask the demo questions
   once before presenting (`demo_questions.txt`): they are saved and come back instantly (⚡).
4. Demo (build prompt §14): report on Ramallah with 1 km health gap → «غيّر المسافة إلى 800 متر» →
   «قارن مع البيرة» → «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟» → open the cited page → «📄 التقرير».


# PalGIS Assistant – System design

This document explains **how the system is built and why**. It follows a shortened
[arc42](https://arc42.org/overview) template; the diagrams use the [C4 model](https://c4model.com/).
Editable diagram sources: [`diagrams/architecture.md`](diagrams/architecture.md), [`diagrams/sequence.md`](diagrams/sequence.md).

Contents: [1 Goals](#1-introduction-and-goals) · [2 Constraints](#2-constraints) · [3 Context](#3-context-and-scope) ·
[4 Solution strategy](#4-solution-strategy) · [5 Building blocks](#5-building-blocks) · [6 Runtime](#6-runtime-view) ·
[7 Deployment](#7-deployment-view) · [8 Cross-cutting concepts](#8-cross-cutting-concepts) ·
[9 Decisions](#9-architecture-decisions) · [10 Quality and evaluation](#10-quality-and-evaluation) ·
[11 Risks and limitations](#11-risks-limitations-and-technical-debt) · [12 Glossary](#12-glossary)

---

## 1. Introduction and goals

**What it is.** A bilingual (Arabic / English) AI assistant that answers spatial planning questions about
Palestinian localities. The user asks in plain language («كم عدد المدارس في نابلس؟», "Which parts of Jenin are more
than 1 km from a health centre?"), and gets a short answer, an interactive map, a table or chart, the sources, every
step taken with the reason for it, and a printable one-page report.

**Who it is for.** Municipal planners and decision makers without GIS skills.

**Coverage.** The West Bank and the Gaza Strip: 463 PCBS localities in 16 governorates (East Jerusalem J1 is not
included; see [§11](#11-risks-limitations-and-technical-debt)).

**Main capabilities**

| Capability | Example question |
|---|---|
| Facilities in an area (schools, health, pharmacies, parks) | «كم عدد الصيدليات في جنين؟» |
| Nearest facilities to a point | "Nearest pharmacy to this point" (after clicking the map) |
| Coverage gap (areas too far from a facility) | «حدد المناطق في رام الله التي تبعد أكثر من 1 كم عن أقرب مركز صحي» |
| Population, change, census, enrolment (PCBS) | "How did the population of Hebron change from 2017 to 2026?" |
| Facilities per 1,000 residents, comparisons | «قارن عدد المدارس لكل 1000 نسمة بين نابلس وجنين» |
| Buildings and roads (counts, footprint, lengths) | «كم مبنى يقع ضمن 100 م من شارع الإرسال؟» |
| Fastest driving route | "Fastest route from Nablus to Ramallah" |
| Rules and regulations (cited from official PDFs) | «ما هي الارتدادات المطلوبة في منطقة سكن أ؟» |
| One-page locality report and per-answer report | «أعطني تقريراً عن بيت لحم» |

**Quality goals (top 3)**

1. **Trustworthy numbers.** Every figure comes from code or a source, never from the language model, and is traceable.
2. **Understandable.** Every answer shows its steps and why each one was needed; the code is readable by beginners.
3. **Robust.** If OpenStreetMap, GeoMOLG or Groq fails, the app explains it clearly in the user's language and keeps working.

---

## 2. Constraints

| Constraint | Consequence |
|---|---|
| University project: 3 students, little GIS experience, 2-week deadline | Simple code, short functions, no clever abstractions |
| Free / open services only | Groq free tier (rate limits), OpenStreetMap, PCBS public tables |
| Groq free tier: ~8,000 tokens/min and 200,000 tokens/day per model | Saved results, a fallback model, short tool summaries |
| Must run on a student laptop with one command | Docker Compose, two containers, database seeded on first start |
| Arabic is the main language | RTL interface, Arabic document search, bilingual messages everywhere |
| Out of scope | Parcels, walking / transit routing, live traffic, checkpoints, neighbourhoods, user accounts, data editing |

---

## 3. Context and scope

![System context](diagrams/img/architecture_context.png)

| Neighbour | What is exchanged | When |
|---|---|---|
| User (browser) | Questions, map selections → answers, maps, tables, reports | Every request |
| Groq API | Prompts and tool schemas → tool calls and answer text; map image → report text | Every new question / report |
| OpenStreetMap | Facilities, roads, buildings, outlines, place names | Bulk load from the Geofabrik extract; on-demand Overpass / Nominatim |
| PCBS | Population projections 2017–2026, census 2017, enrolment | Downloaded once into CSV files |
| Ministry of Local Government | Building regulations (PDF) | Downloaded once and indexed |
| GeoMOLG ArcGIS | Master-plan land use at a point | Optional; switched off (no public URL) |

---

## 4. Solution strategy

| Problem | Approach |
|---|---|
| Understand free-form Arabic / English questions | An LLM **agent** (LangChain `create_agent` + Groq `gpt-oss-120b`) chooses among 18 tools |
| Correct numbers | The model never computes: tools run tested SQL in **PostGIS**, measured in EPSG:32636 (metres) |
| Connect different data sources the same way | **MCP servers** for PCBS, documents, OSM and ArcGIS, started once and kept open |
| Answer rules questions without inventing | **Hybrid RAG** (vectors + BM25) over the official PDFs; answers cite title, page and article |
| Driving routes | **pgRouting** on the OSM road network (Dijkstra, time cost from speed per road class) |
| Slow / limited LLM and APIs | **Saved results** (answer cache by meaning + step cache), data saved in PostGIS, fallback model |
| Explainability | A **tool log** with a reason for every step, shown in the chat and the report |

---

## 5. Building blocks

![Containers](diagrams/img/architecture_containers.png)

| Block | Folder / file | Responsibility | Owner |
|---|---|---|---|
| Web app | `frontend/` | React + TypeScript SPA: chat, Leaflet map and drawing, tables, charts, report and documents pages, AR/EN | Student C |
| Backend API | `backend/main.py`, `backend/sessions.py` | FastAPI endpoints, per-user sessions, answer snapshots | Student C |
| Reports | `backend/report.py`, `backend/answer_report.py`, `backend/ai_report.py` | Locality report, per-answer report, AI-written report text with number check | Student C |
| Agent | `agent/agent.py`, `agent/prompts.py` | Runs the model with the tools, fallback model, error messages | Student A |
| Analysis tools | `agent/tools.py` | The 10 tools we wrote (study area, facilities, gap, route, …) | Student A |
| Saved results | `agent/answer_cache.py`, `agent/step_cache.py` | Answer cache by meaning, cache of heavy SQL steps | Student A |
| Tool log and reasons | `agent/tool_log.py`, `agent/tool_reasons.py` | Logs each step with its reason, in both languages | Student A |
| MCP hub | `agent/mcp_hub.py`, `mcp_servers.json` | Starts the 4 MCP servers once and keeps their sessions open | Student A |
| OSM data access | `agent/osm_data.py`, `agent/built_data.py` | Facilities, buildings and roads, saved in PostGIS | Student A |
| Spatial library | `geo/helpers.py`, `geo/routing.py`, `geo/palestine.py`, `geo/db.py` | Spatial SQL, routing, Palestine outline, tables | Student A |
| OSM downloads | `geo/osm_extract.py`, `geo/osm_fallback.py`, `scripts/load_osm.py` | Geofabrik extract (bulk), Overpass (on demand) | Student A |
| PCBS server | `pcbs_server/` | 6 MCP tools over the PCBS CSV files | Student B |
| Documents server | `docs_server/` | PDF indexing and hybrid search (3 MCP tools) | Student B |
| ArcGIS server | `arcgis_server/` | 2 MCP tools for GeoMOLG land use (off) | Student A |
| Database | `db/` | PostgreSQL 17 + PostGIS 3.6 + pgRouting image and seed data | Student A |

The full list of tools, endpoints and tables is in the [reference](reference.md).

---

## 6. Runtime view

### 6.1 Asking a question (`POST /api/ask`)

![Asking a question](diagrams/img/sequence_ask.png)

1. The web app sends the question, the interface language and the session id.
2. A small model call turns the question into a fixed "meaning" (task, places, facility types, numbers). Code turns
   places into PCBS codes and builds a key. If the same key was answered in the last 7 days, the saved answer is
   returned at once (no tools, no big model), marked ⚡ with a «إعادة الحساب» (Recompute) button.
3. Otherwise the main model receives the system prompt, the last 4 turns, the question and the tool schemas.
   It calls tools (at most 6), each with a short reason. PCBS tools go straight to the PCBS MCP server; the analysis
   tools run spatial SQL in PostGIS and download OSM data only when it is not saved yet.
4. Tools return short JSON summaries to the model and put the map layers, tables and charts in the session.
5. The model writes the answer in the user's language. If it is worth saving (no error, no failed step, no question
   back to the user), it is stored. The backend keeps a snapshot for the answer's report.

### 6.2 The answer report (`GET /api/report/answer/{id}`)

![Answer report](diagrams/img/sequence_report.png)

A vision model writes the title, summary, findings and up to 3 recommendations from the question, the answer, the
tool results and the map image. `check_numbers` removes every sentence containing a number that is not in those
inputs. If the model fails, the report shows the data only. The user prints it or saves it as PDF.

### 6.3 Failure behaviour

| Failure | What the user sees |
|---|---|
| Groq rate limit on the main model | ⏳ notice; the question is answered by the fallback model |
| Both models limited | ⚠️ "Groq usage limit reached, wait a minute" (in the user's language) |
| An MCP server does not start or answer in 20 s | That server is marked unavailable in the status panel; the rest works |
| OpenStreetMap unreachable | An older saved download is used and its date is given; otherwise a clear message |
| PostGIS down | Banner «قاعدة البيانات المكانية غير متاحة» / "The spatial database is not available" |
| Place not found / ambiguous | The assistant asks which locality is meant |

---

## 7. Deployment view

```
Laptop (Docker Desktop)
├── container db    palgis-db         PostgreSQL 17 + PostGIS 3.6 + pgRouting   host port 127.0.0.1:5433
│     volume pg-data                  (seeded from db/seed/*.sql.gz on first start)
└── container app   palgis-assistant  Python 3.13: FastAPI + built React app + agent + 4 MCP servers (stdio)
      port 8000                       http://localhost:8000  (API docs: /docs)
      volumes  .:/app (project folder), hf-models (embedding model), docs-index (search index)
```

- `docker compose up --build` builds both images; the app waits until the database is healthy.
- On first start with an empty volume, the database loads the seed (`db/seed/`): locality outlines, facilities and
  roads for all of Palestine, and buildings for Ramallah & Al-Bireh. The app then loads the governorate outlines
  from `geo/data/` and builds the routing network in the background (about 20 s); route questions asked before that
  get a "road network is being prepared" message.
- The Groq key is read from `.env` (never committed). The app is meant for local use; it has no login.

---

## 8. Cross-cutting concepts

### 8.1 Coordinates and measurement
Geometry is stored in EPSG:4326 (longitude / latitude) and **measured in EPSG:32636** (UTM zone 36N, metres) with
`ST_Transform`. 1 dunam = 1,000 m². In Python, geometries are GeoJSON dicts; all geometry work is SQL in PostGIS.

### 8.2 Numbers come from code, not from the model
The model chooses tools and words. Counts, areas, distances, rates and percentages come from tools and SQL. Report
text written by the model is checked by `check_numbers` (sentences with unknown numbers are removed).

### 8.3 Rules answers only from retrieved passages
Rules questions use `search_documents` (hybrid: ChromaDB vectors with `multilingual-e5-base` + BM25 with light
Arabic stemming, merged by reciprocal-rank fusion). Answers cite «(المصدر: العنوان، صفحة …، المادة …)». If nothing
relevant is found (similarity below `DOCS_MIN_SIMILARITY`), the assistant says so instead of guessing.

### 8.4 Data honesty
- OSM results are called "mapped facilities" (المرافق المسجّلة على الخريطة): "not found" does not mean "does not exist".
- PCBS figures carry their year, type (census / projection / administrative) and source. Gaza figures are pre-war projections.
- Sample rows (if any) are labelled, and the interface shows a warning banner.
- Localities without an OSM outline use a 2 km circle around the PCBS centre, labelled "approximate".

### 8.5 Two languages
Every interface text is in `frontend/src/i18n/ar.ts` and `en.ts` (type-checked to match); every fixed backend message
exists in both languages. The answer language follows the question. Arabic is right-to-left.

### 8.6 Explainability (steps and reasons)
Every tool the model can call has an optional `reason` argument. Each logged step stores the model's reason and a
fixed bilingual explanation from `agent/tool_reasons.py`. The chat shows them under «كيف حصلنا على هذه النتيجة؟»
("How did we get this result?") with a «لماذا؟» (Why?) column; the answer report repeats them.

### 8.7 Saved results
| Cache | Key | Kept | Notes |
|---|---|---|---|
| Answer cache (`answer_cache` table) | SHA-256 of the question's meaning (task, kind of answer, PCBS codes, facility types, numbers), plus the map selection when the answer can depend on it, plus the language | 7 days | Invalidated when data, catalogue, system prompt, tools or `CACHE_VERSION` change; shared by all users |
| Step cache (`step_cache` table) | Step name + inputs + dates of the OSM downloads used | 7 days | Coverage gap, built-up, buildings near road, fastest route |
| OSM downloads (`osm_fetch`, `feature_fetch`) | Bounding box (any saved box that covers it) | 7 days | Older copy used if OSM is unreachable |

`SAVED_RESULTS=0` turns the two result caches off. `python -m geo.db --clear-cache` empties them.

### 8.8 Privacy and security
- No user accounts. Each browser gets a random session id (`X-Session-Id`); conversations live in memory and are
  forgotten after 12 hours unused.
- Sent to Groq: the question, the last 4 questions and answers, short tool summaries, and (for reports) the map image.
  No personal data is needed to use the system.
- The API key lives only in `.env` (git-ignored). The database password is a local development password, and the
  database port is bound to `127.0.0.1`.
- The model cannot run SQL: tools use fixed, parameterised queries.

---

## 9. Architecture decisions

| # | Decision | Alternatives considered | Why |
|---|---|---|---|
| D1 | LLM agent with tools; the model never computes | Let the model answer directly | Numbers must be correct and traceable |
| D2 | PostGIS for all geometry (since 2026-12-03) | Shapely / GeoPandas in Python | One engine, exact metric measurement, needed by pgRouting |
| D3 | MCP for data sources | Direct function calls | One protocol for ready-made and own servers; failures isolated |
| D4 | Reuse the existing `osm-mcp-server` | Write our own OSM server | Required by the brief; less code |
| D5 | Bulk OSM load from the Geofabrik extract (2026-12-08) | Tiled Overpass downloads | Overpass cut busy answers short (lost about half the schools); the extract is complete and takes ~2 min |
| D6 | pgRouting, fastest driving route (2026-12-05) | External routing API | Works offline on our data; we can state the limits |
| D7 | Groq `gpt-oss-120b`, fallback `gpt-oss-20b`, temperature 0 | Paid APIs, local models | Free, fast, good tool calling |
| D8 | Hybrid RAG (vectors + BM25) | Vectors only | Arabic legal terms and article numbers match better with keywords |
| D9 | Answer cache by meaning, exact key only | Similarity search over questions | A wrong reuse is worse than recomputing |
| D10 | Docker Compose with a seeded database | Manual install | One command on any laptop |
| D11 | Our own small read-only ArcGIS MCP server | An existing one | No established open-source ArcGIS REST MCP server was found |
| D12 | Overpass fallback next to `osm-mcp-server` | MCP server only | Its `search_category` drops features mapped as areas and gets HTTP 406 (no User-Agent); see [osm_tools.md](osm_tools.md) |

---

## 10. Quality and evaluation

| Check | How | Result |
|---|---|---|
| Unit tests | `pytest`: fake LLM, fake OSM, fake embeddings, real PostGIS | 104 tests, all passing |
| Tool choice | `scripts/run_eval.py`: 45 questions in 10 categories (`tests/test_questions.csv`) | 42/45 (93%) used the expected tool; target ≥ 85% |
| Numbers | Expected values from separate SQL queries (EPSG:32636); QGIS check planned | Examples: 11 schools within 500 m of the test point; Ramallah health gap 2,868 dunams = 12.8% at 1,000 m |
| Report text | `check_numbers` removes sentences with numbers not in the inputs | Automatic, on every report |

The 3 misses: D6 (a nonsense rules question answered "no documents" without searching), 23 (land use: the layer is
off, the model listed layers instead of querying the point – the answer was still correct), N2 (Hebron was
ambiguous, the model asked a question back while on the rate-limited fallback model). Results: `tests/results.csv`.

---

## 11. Risks, limitations and technical debt

| Item | Effect | Mitigation / next step |
|---|---|---|
| OSM completeness | Counts are "mapped facilities"; Gaza data may be out of date | Stated in every answer |
| Locality outlines | 310 of 459 localities use a 2 km circle (no OSM outline) | Labelled "approximate"; add official PCBS boundaries |
| 68 localities without a map point | Not in the locality list | Fill lat/lon in `pcbs_server/data/localities_review.csv` and re-run |
| Census 2017 | Only Ramallah & Al-Bireh governorate | Add other governorates' tables |
| East Jerusalem (J1) | Not covered | Not in PCBS locality tables or OSM governorate outlines |
| "Best place to build" | Based only on distance to existing facilities (coverage gap); no land use, slope, price or ownership | Stated in the answer; add GeoMOLG land use and population density later |
| Routing | Estimated times, no traffic, one-way streets and checkpoints ignored, Gaza ↔ West Bank refused | Stated in every route answer |
| GeoMOLG land use | Server built, switched off | Set `GEOMOLG_LANDUSE_URL` when a public service is available |
| Groq free tier | About 10–20 new questions per day per model at heavy use | Saved results; shorter prompt; paid tier |
| Temperature 0 | Reduces but does not remove variation in wording | Saved results give identical repeat answers |
| Sessions in memory | Lost on restart; single server | Fine for a local demo |

---

## 12. Glossary

| Term | Meaning |
|---|---|
| Agent | The LLM plus the tools it can call in a loop until it can answer |
| Coverage gap | Part of a study area farther than a set straight-line distance from every mapped facility |
| Dunam (دونم) | 1,000 m² |
| EPSG:4326 / EPSG:32636 | Longitude/latitude (storage, display) / UTM zone 36N in metres (measurement) |
| Locality (تجمع) | A PCBS statistical locality: city, town, village or refugee camp |
| MCP | Model Context Protocol: a standard way to expose tools to an LLM application |
| PCBS code | The Palestinian Central Bureau of Statistics identifier of a locality |
| pgRouting | PostgreSQL extension for shortest / fastest path on a road network |
| RAG | Retrieval-augmented generation: search documents, then answer from the passages found |
| RRF | Reciprocal-rank fusion: merges the vector and keyword search rankings |
| Study area (منطقة الدراسة) | The area an analysis runs on: a locality, a clicked point with a radius, or a drawn polygon |
| Saved result (⚡) | An answer reused from the answer cache instead of running the tools again |


# Build prompt — PalGIS Assistant: new React UI

## 1. Your role and how to work

You are a senior frontend engineer and product designer. Rebuild the PalGIS Assistant web UI in
`frontend/` into a polished, comprehensive, professional GIS decision-support interface. The
current UI works but looks like a basic prototype (see Section 3).

Before writing any code:
1. Read `CLAUDE.md`, `README.md`, `backend/main.py`, `backend/report.py`, `frontend/src/types.ts`,
   `frontend/src/api.ts`, `frontend/src/i18n.ts` and every file in `frontend/src/components/`.
2. Run the app (`docker compose up --build`, then http://localhost:8000) and click through every page.
3. Write a short plan: the component tree, the new libraries and why, and any backend change you
   need. **Stop and show me the plan before building.**

Then work in the phases in Section 10. After each phase, stop and report: what you built, how to
see it, screenshots if you can take them, and any assumptions. If something here is unclear or
conflicts with the existing code, say so and propose the simplest option. Do not silently invent
behaviour.

The team is three university students who must understand and present this code. Prefer clear,
well-named components and plain hooks over clever abstractions. Comment anything non-obvious.

---

## 2. Project context (do not change these)

- **Backend:** FastAPI in `backend/main.py`, served on port 8000. It also serves the built React app.
  Every request sends an `X-Session-Id` header (a random id the browser keeps).
  Endpoints: `GET /api/meta`, `GET /api/state`, `POST /api/ask`, `POST /api/area/locality|point|polygon|radius`,
  `POST /api/clear`, `POST /api/report`, `GET /api/report?lang=`, `GET /api/documents`, `GET /api/passage`, `GET /api/health`.
- **Keep the API contract.** Reuse the existing request and response shapes. You may add small,
  backward-compatible backend changes only if the UI truly needs them (for example a streaming
  endpoint or an extra field). List each one in your plan, and keep the existing tests passing.
- **Data rules the UI must respect** (from `CLAUDE.md`):
    - Never show SAMPLE PCBS data as official. Keep a clear but tasteful sample-data warning
      everywhere figures appear (header badge, report, stat cards).
    - OSM facilities are always "mapped facilities" (المرافق المسجّلة على الخريطة) that may be incomplete.
    - Every figure shows its source, year and type (census / projection / governorate-level).
    - Document answers show citations (title, page, article), and the user can open the full page text.
    - "© OpenStreetMap contributors" is always visible on the map and in the report.
    - The UI never crashes. Server down, rate limit (429), timeout and network errors all show a clear
      message in the current language, and the rest of the app keeps working.
- **Languages:** Arabic (default, right-to-left) and English (left-to-right), switchable at any time.
  Arabic is the primary audience. Design it RTL-first, then check LTR.
- **Pilot scope:** Ramallah and Al-Bireh only. Facility types: schools, health, pharmacies, parks/playgrounds.
  Do not add features outside the existing scope (no accounts, no data editing, no routing).

---

## 3. Problems in the current UI (fix all of them)

From the current screens:
1. Generic look: plain white cards, default spacing, weak typography and hierarchy; it reads as a demo.
2. The answer text shows raw model citation markers like `【locality_report】`. Strip any
   `【…】` / `[tool_name]` markers before rendering. Better still, turn tool references into small
   "source" chips linked to the tool log.
3. Answers are walls of text. Key numbers are not visually separated from the explanation.
4. The map, the table and the answer are not linked: clicking a table row or a facility in the
   answer does nothing on the map, and the reverse.
5. The table under the map is long and unstructured: no search, no filter by type, no sorting
   indicators, no paging, and there are duplicate-looking names.
6. The report page is an iframe-like block with a long scroll, small type, and a list of
   "184 more facilities" text. The map and chart in the report are static images with weak styling.
7. The study area is only a small caption line. The user cannot easily see or change what area,
   radius or drawn polygon is active.
8. The "Send" button looks disabled. There is no keyboard hint, no "thinking" state showing which
   tools are running, and no way to stop or retry.
9. The tool log («كيف حصلنا على هذه النتيجة؟») is a plain table. It is the project's core
   transparency feature and deserves a clear, readable timeline.
10. The legend covers part of the map. Layer visibility is only in the sidebar, far from the map.
11. No real empty states, loading skeletons, or error states. Server status is hidden in a collapsed panel.
12. It does not work well on narrow screens (laptops at 1280 px, tablets).

---

## 4. Design direction

- **Feel:** a modern, calm, trustworthy government/GIS analytics tool. Think of a clean planning
  dashboard: generous whitespace, clear hierarchy, restrained colour, data first.
- **Brand palette:** a deep blue primary (keep close to the current `#1f5fbf`), neutral greys,
  and semantic colours used consistently everywhere: schools blue, health red, pharmacies green,
  parks dark green, coverage gap red, served area translucent green, warnings amber.
  All text meets WCAG AA contrast.
- **Typography:** an Arabic-first font pair, for example IBM Plex Sans Arabic or Noto Kufi Arabic for
  headings and Noto Naskh Arabic or IBM Plex Sans Arabic for body, with Latin fallbacks. Self-host the
  fonts (from npm `@fontsource/...`), so the app does not depend on Google Fonts at runtime. Use
  tabular figures for numbers.
- **Numbers:** format with `Intl.NumberFormat` for the current locale (`ar-PS` or `en`). Let the
  team choose Arabic-Indic (٤٧٬٠٢١) or Western digits in Arabic mode with a single setting;
  default to Western digits.
- Light theme first. A dark theme is a nice-to-have (Phase 6), not required.

### Suggested stack additions (justify in your plan; change if you have a better simple option)
- **Tailwind CSS v4** with logical properties (`ms-`, `me-`, `ps-`, `pe-`, `start-`, `end-`), so RTL
  and LTR work without duplicate styles.
- **shadcn/ui** (Radix primitives) for accessible dialogs, sheets, tabs, tooltips, dropdowns, toasts,
  command palette. Copy only the components you use.
- **lucide-react** for icons.
- **TanStack Query** for server state (meta, state, documents), with retries and loading/error states.
- **TanStack Table** for the data table (sorting, filtering, paging, column visibility).
- Keep **react-leaflet**, **leaflet-geoman** and **Recharts** unless you have a strong reason to switch.
- **Vitest + React Testing Library** for unit tests, and **Playwright** for one end-to-end smoke test.

---

## 5. Layout

### App shell
- **Top bar:** logo and name, a page switcher (Assistant · Report · Documents), the active study area
  as a clickable chip (opens the study-area panel), a sample-data badge (amber, with a tooltip
  explaining), a server-status indicator (green/amber/red dot with a popover listing each MCP server,
  the database and the Groq model), and the language toggle.
- **Assistant page, desktop (≥ 1280 px):** three regions. The chat panel is on the start side
  (right in Arabic), about 420–480 px wide and resizable. The map fills the rest. A results drawer
  sits at the bottom of the map area and can be collapsed, half-open or full-height.
- **Tablet and laptop (768–1279 px):** chat and map side by side with a narrower chat; results
  drawer as tabs.
- **Narrow (< 768 px):** tabs or a segmented control for Chat / Map / Results; the composer stays
  fixed at the bottom.
- The left sidebar from the current UI goes away. Its controls move to where they are used:
  locality, radius and drawing go to the study-area panel; facility types go to the map layer control;
  report and clear go to the chat header.

---

## 6. Features by area

### 6.1 Study-area panel (a popover or side sheet)
- Three modes, as a segmented control: **Locality** (searchable combobox of localities with Arabic
  and English names and governorate), **Point + radius** (instructions, current coordinates, radius
  slider with number input, 50–5000 m), **Draw area** (start drawing, clear, area in dunams).
- Show the boundary source and an "approximate boundary" badge when it applies.
- Changing the area calls the existing `/api/area/*` endpoints and updates the map immediately.

### 6.2 Chat
- Message bubbles with clear user vs. assistant styling, timestamps and the model used.
- Assistant answers render Markdown safely (no raw HTML). Strip raw citation markers (Section 3.2).
- **Key figures card:** when an answer's view includes figures (population, counts, rates, gap %),
  show them as compact stat chips above or below the text, each with its source and year in a tooltip.
- **Citations ("المصادر"):** compact chips with title, page and article. Clicking one opens a side
  sheet with the full page text (from `/api/passage`), the cited passage highlighted, and the source link.
- **"How did we get this result?":** a collapsible vertical timeline. Each step shows an icon per
  server (OSM, PCBS, Docs, ArcGIS, PostGIS/helpers), the tool name in plain language, the inputs,
  a one-line result, and the duration. Show the total time and number of tool calls.
- **Composer:** auto-growing textarea, Enter to send, Shift+Enter for a new line, a clearly
  enabled Send button, a character limit hint, and a "Stop" button while waiting (cancel the
  request on the client).
- **Waiting state:** a typing indicator with rotating friendly status lines ("reading the population
  tables…", "finding mapped health facilities…"). If you add a streaming endpoint (see Phase 5),
  show the real tool calls live as they happen.
- **Message actions:** copy answer, retry, "show on map" (re-applies that answer's layers), and
  "open report" when `has_report` is true.
- **Notices** (rate limit / fallback model / source unavailable) as inline callouts, not plain text.
- **Example questions** on first load: a grid of cards grouped by Facilities, Statistics,
  Combined analysis and Rules documents, each with an icon. Clicking one sends it. Questions that
  need a point say so and switch the map to point mode.
- **Follow-up suggestion chips** after an answer (e.g. «غيّر المسافة إلى 800 متر», «قارن مع البيرة»,
  «أعطني تقريراً»), chosen from simple rules on the last tools used. No extra LLM calls.

### 6.3 Map
- Basemap switcher: OSM standard, a light/grey basemap, and satellite if a free no-key source exists
  (otherwise skip satellite and say so). Always keep "© OpenStreetMap contributors".
- Layers: study area (outline), served area (translucent green), coverage gap (red, hatched or
  semi-transparent), facility markers by type. A compact, collapsible **layer and legend control** on
  the map with toggles and counts per layer, which replaces the sidebar checkboxes.
- **Markers:** custom SVG pins per facility type (not default Leaflet icons). Cluster markers when
  zoomed out (`react-leaflet-cluster` or similar). Hover shows the name; click opens a styled popup:
  name (Arabic and English when available), type, distance, and the OSM id as a link to openstreetmap.org.
- **Linking:** hovering or selecting a table row highlights and pans to the marker; clicking a marker
  highlights its table row. Facilities named in an answer can be clicked to fly to them.
- Click to set a point (with a crosshair cursor in point mode), draw polygons with geoman, a radius
  circle preview, a scale bar, zoom-to-study-area and zoom-to-results buttons, and a full-screen toggle.
- Fit bounds to the new results after every answer, with a smooth animation.
- Gap layer tooltip: gap area in dunams and % of the study area, and the distance used.

### 6.4 Results drawer (bottom of the map)
Tabs, each with a count badge:
- **Facilities:** TanStack Table with search, type filter chips, sortable columns (name, type,
  category, distance), paging or virtual scrolling, column visibility, CSV export with an Arabic-safe
  BOM, and row ↔ marker linking. Mark facilities with no name as "unnamed" (بدون اسم) in muted text.
- **Statistics:** PCBS figures as cards or a table with value, unit, year, type badge
  (census / projection / governorate), and source link.
- **Chart:** the Recharts chart for the current view (population trend line, per-1,000 comparison
  bars, population-change bars). Arabic-aware axes and tooltips, locale number formatting,
  semantic colours, a title, a source note, and a "download PNG" button.
- **Comparison:** when two localities are compared, a side-by-side card layout with the
  difference highlighted.

### 6.5 Report page
Rebuild the report as a real React page using the same data the backend uses (add a JSON
endpoint such as `GET /api/report/data` if one does not exist; keep the existing HTML endpoint working).
- An A4-proportioned "paper" layout centred on a grey background, with a toolbar on top:
  language, download HTML, print / save as PDF.
- Content: title, locality, governorate, date. A sample-data banner when it applies. A row of stat
  cards (population and type, change %, counts and per-1,000 rates by type, health gap %). A live
  interactive map (non-draggable) with the gap and facilities. The population chart.
  Up to 3 preliminary recommendations, each tied to its figure. A facilities summary by type (counts),
  with the full list collapsed or on a second page. The "Data sources and limitations" box.
- **Print CSS:** `@page A4`, hide the toolbar and app chrome, avoid breaking cards across pages,
  keep the map and chart readable in print. The one-page summary must fit on page 1.
- Empty state when there is no report yet: explain how to make one, with a button.

### 6.6 Documents page
- Cards or a table of indexed documents: title, issuer, year, type badge, scope, page count, link.
- The indexing report: flagged scanned pages and skipped files, as warning badges.
- A search box that calls the existing search through the agent, or a direct endpoint if you add one,
  showing passages with title, page and article.
- An empty state explaining how to add PDFs (`docs_server/documents/` + `catalogue.csv`).

### 6.7 System states (all pages)
- Loading skeletons for meta, state and documents.
- Error boundaries per region (map, chat, results), so one failure does not blank the app.
- Toasts for transient events (area changed, report ready, CSV downloaded).
- A clear banner when the backend or database is unreachable (503), with a retry button.
- Rate-limit (429) and fallback-model notices shown in the chat as callouts.

---

## 7. RTL and internationalisation

- Put every user-facing string in `frontend/src/i18n.ts` (or split it into `locales/ar.ts` and
  `locales/en.ts`). No hard-coded strings in components.
- Set `dir` and `lang` on `<html>` when the language changes. Use logical CSS properties only.
- Mirror direction-dependent icons (arrows, chevrons, drawer handles) in RTL. Do not mirror the map,
  charts' time axes, or numbers.
- Charts: in Arabic, keep time axes reading left-to-right (2017 → 2026) but use Arabic labels.
- Test every page in both languages at 1440 px, 1280 px, 768 px and 390 px wide.

---

## 8. Accessibility and quality

- Keyboard navigation for everything (composer, chips, table, dialogs, layer control). Visible focus rings.
- ARIA labels on icon buttons, `aria-live="polite"` for new answers and status messages.
- Respect `prefers-reduced-motion`.
- Colour is never the only signal: facility types also differ by icon shape.
- Performance: lazy-load the report and documents pages, memoise heavy map layers, and keep the
  initial JS bundle reasonable (report the size after `vite build`).
- TypeScript strict mode, no `any` in new code, ESLint with the React hooks rules.

---

## 9. Structure (suggested)

```
frontend/src/
  app/            App shell, router (react-router or a simple state switch), providers
  api/            api client (keep X-Session-Id handling), TanStack Query hooks
  components/ui/  shadcn/ui primitives you actually use
  features/
    chat/         ChatPanel, MessageList, Message, Composer, Citations, ToolTimeline, ExampleQuestions
    map/          MapView, LayerControl, FacilityMarker, StudyAreaLayer, GapLayer, DrawControls
    study-area/   StudyAreaPanel
    results/      ResultsDrawer, FacilitiesTable, StatsPanel, ChartPanel, ComparisonPanel
    report/       ReportPage, ReportPaper, print.css
    documents/    DocumentsPage, PassageSheet
    system/       StatusIndicator, SampleBadge, ErrorStates, Toasts
  i18n/           ar.ts, en.ts, useT()
  lib/            formatters (numbers, distances, dunams), stripCitationMarkers, colours
  types.ts
```

---

## 10. Phases (stop and report after each)

| Phase | Deliverable | Done when |
|---|---|---|
| 1. Plan | Component tree, libraries, backend changes (if any), screenshots of the current UI | I approve the plan |
| 2. Foundation | Tailwind + shadcn/ui set up, fonts, design tokens, i18n structure, app shell with top bar, page switching, language toggle, status indicator, sample badge | Both languages render the shell correctly at all four widths |
| 3. Chat + study area | Chat panel, composer, example questions, message rendering with marker stripping, citations sheet, tool timeline, notices, follow-up chips, study-area panel | The demo questions work from the new chat |
| 4. Map + results | New map with custom markers, clustering, layer/legend control, basemaps, linking, results drawer with table, stats, chart, comparison | Map ↔ table linking works; CSV export opens correctly in Excel with Arabic |
| 5. Report + documents | React report page with print CSS, documents page, optional streaming of tool calls (only if simple; propose it first) | The Ramallah report prints on A4 with the summary on page 1 |
| 6. Polish + tests | Loading/empty/error states everywhere, accessibility pass, optional dark theme, Vitest tests for formatters, marker stripping, i18n and key components, one Playwright smoke test of the demo scenario | `npm run build` succeeds, tests pass, `docker compose up --build` serves the new UI |

---

## 11. Acceptance: the demo scenario must work end to end, in Arabic and English

1. Ask «أعطني تقريراً عن رام الله، وحدد المناطق التي تبعد أكثر من كيلومتر عن أقرب مركز صحي».
   See a short answer with key-figure chips, mapped health facilities, green served areas and red gaps,
   the facilities table, the 2026 projected population with source, and no raw `【…】` markers.
2. Type «غيّر المسافة إلى 800 متر» (or click the suggestion chip). The gap updates without asking for the place.
3. Type «قارن مع البيرة». Get the comparison panel and chart.
4. Ask «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟». Get an answer with citation chips; open the cited page.
5. Open the report. It looks professional on screen and prints on A4.
6. Stop the OSM server (set `"enabled": false` in `mcp_servers.json` and restart). The app shows a clear
   "OpenStreetMap source unavailable" message, and statistics questions still work.

---

## 12. Do not

- Do not change the agent, MCP servers, prompts or geometry logic, except small backward-compatible
  API additions you listed in the plan and I approved.
- Do not remove the sample-data warnings, the OSM attribution, the citations or the tool log.
- Do not add external services that need API keys, analytics or tracking.
- Do not load fonts, map libraries or icons from CDNs at runtime if an npm package exists
  (map tiles from OSM are fine).
- Do not hard-code text in components; all text goes through i18n.
- Do not write long, abstract code. Three students must be able to explain every component.


# PalGIS Assistant – User guide

For planners and anyone using the app. No GIS knowledge is needed.
To install and start the app, see [setup_guide.md](setup_guide.md) (one command: `docker compose up --build`).

## 1. First steps

1. Open <http://localhost:8000>.
2. Choose the language with the **English / العربية** button at the top. It changes the interface, the answers and
   the reports. You can also simply ask in either language: the answer follows the language of the question.
3. Type a question in the chat box («اكتب سؤالك هنا…» / "Type your question here…") and press **Send / إرسال**.

Try: «كم عدد المدارس في نابلس؟» or "Show the areas in Ramallah more than 1 km from the nearest health centre".

## 2. The screen

| Part | What it does |
|---|---|
| **Study area** panel (منطقة الدراسة) | Search and choose a locality, set the radius around a clicked point, choose facility types for the map |
| **Map** (الخريطة) | Shows the study area, facilities, coverage gaps (red), buildings, roads and routes. A legend explains the colours |
| **Chat** (المحادثة) | Your questions and the answers, with sources and the steps taken |
| **Table and chart** | The numbers behind the answer; **⬇️ Download the table (CSV)** |
| **Pages**: Assistant · Report · Documents | The locality report page and the list of indexed regulations |
| **System status** dot | Green = all services running. Click it to see each data source and the language model |

## 3. Choosing where to ask about

You can name the place in the question («في جنين»), or set the study area on the map first:

| Study area | How |
|---|---|
| A locality | Name it in the question, or search for it in the Study area panel |
| A point with a radius | Click the map, then set the radius (50–5,000 m). Useful for "nearest" questions |
| Your own area | Use the drawing tools (top-left of the map) to draw a polygon or rectangle |
| Route points | Click **🧭 Route between two points**, click A then B, then **Find the fastest route** |

About two thirds of localities have no outline in OpenStreetMap. For them the study area is a **2 km circle around
the locality centre**, marked "approximate".

## 4. What you can ask

| Topic | Examples |
|---|---|
| Facilities (schools, health, pharmacies, parks) | «ما هي الصيدليات في البيرة؟» · "How many schools are in Tubas?" |
| Nearest facility | (click a point) «ما أقرب مركز صحي إلى هذه النقطة؟» |
| Coverage gaps / where to build | «حدد المناطق في الخليل التي تبعد أكثر من كيلومتر عن أقرب مركز صحي» · «أين أفضل مكان لبناء مدرسة في جنين؟» · then «غيّر المسافة إلى 800 متر» |
| Population (PCBS) | "Population of Bethlehem in 2026" · «كيف تغيّر عدد سكان نابلس بين 2017 و2026؟» |
| Comparisons and rates | «قارن عدد الصيدليات لكل 1000 نسمة بين رام الله ونابلس» |
| Buildings and roads | «كم عدد المباني في البيرة؟» · «كم مبنى يقع ضمن 100 م من شارع الإرسال؟» |
| Fastest route | "Fastest route from Nablus to Ramallah" · «أقصر وقت من هذه النقطة إلى أقرب مستشفى» |
| Rules and regulations | «ما هي نسبة البناء المسموحة في منطقة سكن ب؟» · "What are the parking requirements for a shop?" |
| Report | «أعطني تقريراً عن قلقيلية» |

Follow-up questions work: the assistant remembers the last 4 questions and answers.
If a place name is ambiguous (two villages with the same name), the assistant asks which one you mean.

## 5. Reading an answer

- **The answer** gives the numbers with their units, year and source.
- **📚 Sources** (المصادر): for rules questions, the document title, page and article. Click to read the page.
- **How did we get this result?** (كيف حصلنا على هذه النتيجة؟): every step, its inputs, a short result, the time
  taken, and **Why?** (لماذا؟): the reason the step was needed.
- **⚡ Saved result** (نتيجة محفوظة): the same question, or one with the same meaning, was answered in the last 7 days,
  so the saved answer is shown at once. Click **Recompute** (إعادة الحساب) to work it out again with the latest data.
- **⏳ notice**: the main language model was busy, so a smaller backup model answered.

## 6. Reports

| Report | How to get it | Content |
|---|---|---|
| **Answer report** | The 📄 link under any answer: "Report of this answer (print or save)" | Question, AI-written summary and findings, map, table, chart, up to 3 recommendations, steps with reasons, sources, data notes |
| **Locality report** | Ask «أعطني تقريراً عن …», or click **📄 Report** in the Study area panel | Population trend, facility counts and rates, health coverage gap, map, chart, recommendations |

Use **🖨️ Print / save as PDF** on the report page. **✨ Rewrite with AI** writes a new text. Any number in the AI
text that does not come from the data is removed automatically.

## 7. Good to know (limits)

- **"Mapped facilities"**: facilities come from OpenStreetMap. If something is not found, it may exist but not be
  mapped. Data in Gaza may not reflect the current situation.
- **Population** figures are PCBS projections (2017–2026); Gaza figures are pre-war projections. Census 2017
  details are available for Ramallah & Al-Bireh only.
- **Distances** for gaps and "nearest" are straight-line distances.
- **"Best place to build"** answers show the areas farthest from existing facilities (the coverage gap). They do
  not consider land use, slope, land price, ownership or zoning: use them as a first screening only.
- **Routes** are estimates by car: no traffic, no checkpoints or closures, one-way streets not considered.
  Routes between Gaza and the West Bank are not possible (the road networks are not connected).
- **Not covered**: East Jerusalem (J1), land parcels, walking or public-transport routes, neighbourhoods.
- **Land use** from GeoMOLG master plans is not available yet.
- If you see «⚠️ تم تجاوز حدّ الاستخدام لدى Groq» ("Groq usage limit reached"), wait a minute and ask again.
  Saved answers still work.

## 8. Problems

| You see | Do this |
|---|---|
| "The PalGIS server cannot be reached" | The app is not running: start it with `docker compose up` |
| "The spatial database is not available" | Start the database: `docker compose up -d db` |
| A data source shows "Error" in System status | Other features still work; tell the team (`scripts.check_servers`) |
| The map is grey | Map tiles need an internet connection |
| A wrong or old answer marked ⚡ | Click **Recompute** |
| Start over | **🗑️ Clear the conversation** |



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
| GeoMOLG (optional) | master-plan land use at a point | terms not confirmed (not used) | – | public access unconfirmed; disabled while `GEOMOLG_LANDUSE_URL` is empty |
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


# PalGIS Assistant – Developer guide

For the team and anyone changing the code. Install first: [setup_guide.md](setup_guide.md).
How the parts fit together: [system_design.md](system_design.md). Exact names and values: [reference.md](reference.md).

## 1. Repository layout

```
agent/          the agent, our 10 analysis tools, saved results, tool log + reasons, MCP hub   (Student A)
geo/            PostGIS helpers, routing, Palestine outline, OSM downloads, database tables     (Student A)
arcgis_server/  MCP server: GeoMOLG land use (off)                                             (Student A)
pcbs_server/    MCP server: PCBS statistics + the CSV files                                     (Student B)
docs_server/    MCP server: PDF indexing and hybrid search + the PDFs                           (Student B)
backend/        FastAPI app, sessions, reports                                                 (Student C)
frontend/       React + TypeScript web app                                                     (Student C)
scripts/        start, data loading, checks, evaluation
db/             database image (PostGIS + pgRouting) and seed data
tests/          evaluation questions and results (unit tests live next to each package)
docs/           this documentation
```

**Web app** (`frontend/src/`)

| File | What it does |
|---|---|
| `app/` (`TopBar.tsx`, `useConversation.ts`, …) | Page layout, language switch, conversation state (asks, recompute, errors) |
| `api/index.ts` | All calls to the backend (`/api/...`) with the session id |
| `components/Chat.tsx` | Messages, sources, the steps table with "Why?", ⚡ saved result + Recompute |
| `components/MapView.tsx` | Leaflet map: layers, legend, click a point, drawing tools, route button |
| `components/Sidebar.tsx` | Study area panel: locality search, radius, facility types, Report and Clear buttons |
| `components/DataPanel.tsx` | Table, chart and CSV download |
| `components/ReportPage.tsx`, `DocumentsPage.tsx` | Report page (print, rewrite with AI) and the indexed documents list |
| `features/` | Study-area chip, status indicator, offline / sample / data notices, error boundary |
| `i18n/ar.ts`, `i18n/en.ts`, `names.ts` | Every interface text in both languages; Arabic / English names of data keys |
| `types.ts`, `index.css` | Shared types; colours and fonts |

## 2. Rules every change must keep

These come from the project brief (full list in `CLAUDE.md`).

1. **Simple code.** Short functions, comments, no clever abstractions: every file must be explainable in a demo.
2. **The model never computes numbers.** Distances, areas, rates and percentages come from tools / SQL only.
3. **Measure in EPSG:32636, display in EPSG:4326.** Keep geometry in SQL (PostGIS); no Shapely / GeoPandas.
4. **Never present sample data as real PCBS data.**
5. **Rules answers only from retrieved passages**, with title, page and article. Never invent them.
6. **OSM = "mapped facilities"**: "not found" does not mean "does not exist".
7. **Ask before adding layers or features**; keep out-of-scope items out (parcels, walking routes, accounts, …).
8. **No secrets in code.** `GROQ_API_KEY` only in `.env`.
9. **The app keeps running** if OSM, ArcGIS or Groq fails: a clear message in the user's language, never a crash.
10. **Two languages everywhere**: every UI text in `frontend/src/i18n/ar.ts` and `en.ts`; every fixed backend
    message in both languages; data sent to the app is language-neutral (keys + `name` / `name_en`).

Style: code, comments and docstrings in English; MCP tool docstrings in English with one Arabic example.
Frontend: Tailwind classes with logical sides (`ms-`, `pe-`, `start-`); colours and fonts only in `src/index.css`.

## 3. Everyday workflow

```bash
docker compose up -d --build                 # app + database
# ... change code (the project folder is mounted into the container; restart the app for Python changes)
docker compose restart app
docker compose run --rm app pytest           # must stay green
cd frontend && npm run build && npm run lint # after frontend changes (type check + lint)
docker compose run --rm app python -m scripts.run_eval   # after changing prompts or tools
```

Commit with your own name. Never commit `.env`, `cache/` or `frontend/dist/`.

## 4. Tests

- **Unit tests** (104): `pytest` from the project root. They are offline: a fake LLM, fake OSM data and
  `EMBED_MODEL=fake`. Tests that need geometry take the `postgis` fixture (`conftest.py`) and are skipped if the
  database is not running. `conftest.py` sets `SAVED_RESULTS=0`; cache tests switch it on themselves.
- **Evaluation**: `scripts/run_eval.py` asks the 45 questions in `tests/test_questions.csv` with the real model
  and writes `tests/results.csv` (tools called, answer, time, whether the expected tool was used).
  Target: expected tool used in ≥ 85% (39/45); current 42/45. It empties the answer cache first so every question is
  really worked out (except the `cache` category, which tests saved answers). One run uses a large part of the Groq
  free daily quota: run it once, not in parallel with other work.
- **Numbers**: fill `qgis_expected` in `tests/test_questions.csv` from QGIS (same area, measured in EPSG:32636) and
  compare with `results.csv`.

## 5. How to …

### Add an analysis tool
1. Write the geometry as SQL in `geo/helpers.py` (or `geo/routing.py`), returning GeoJSON dicts and plain numbers.
2. Add an `@tool` function in `agent/tools.py` → `build_local_tools`. Short docstring in English + one Arabic example.
   Log each step with `log(...)`; put map layers / table / chart in `S.view`; return a short JSON summary.
3. Add the step name to `agent/tool_reasons.py` (step name and reason in both languages). `test_reasons.py` fails
   until every logged step has one.
4. If it is slow, wrap the heavy call with `step_cache.run(...)`.
5. Bump `CACHE_VERSION` in `agent/answer_cache.py` if it changes existing answers.
6. Add a unit test (offline) and an evaluation question; run `pytest` and `scripts.run_eval`.

### Add a regulation document
1. Put the PDF in `docs_server/documents/` and add one row to `catalogue.csv` (only catalogued PDFs are indexed).
2. Restart the app (the index is rebuilt when PDFs or the catalogue change) or run `python -m docs_server.build_index`.
3. Check `docs_server/index_report.csv` for scanned pages (no OCR) and fixed reversed-Arabic lines.
4. Run `python -m scripts.calibrate_docs` and set `DOCS_MIN_SIMILARITY` in `.env` if it suggests a new value.
5. If you change the indexing code, bump `build_index.INDEX_VERSION`.

`python -m scripts.download_documents` re-downloads the 5 MoLG regulations (list at the top of the script).

### Update PCBS data / add missing localities
- Run `python -m scripts.prepare_localities` to rebuild `localities.csv`, `population.csv`, `governorates.csv`,
  `enrolment.csv` and the region outlines from the PCBS pages.
- Localities it could not place are in `localities_review.csv`: type their lat / lon there and run it again.
  Never invent coordinates.
- A new PCBS Excel table: save it in `pcbs_server/raw/`, edit the SETTINGS block of `pcbs_server/prepare_data.py`
  (file, sheet, columns) and run `python -m pcbs_server.prepare_data`.
- Changing the CSV files changes the data version, so saved answers are not reused.

### Refresh OpenStreetMap data
- `python -m scripts.load_osm` downloads the Geofabrik extract (~120 MB, kept in `cache/geofabrik/`), saves
  facilities and roads for all of Palestine, buildings for Ramallah & Al-Bireh, builds the routing network and clears
  saved answers. Options: `--buildings <governorate>` (buildings for another governorate before a demo), `--force`
  (download again), `--boundaries` (fetch locality outlines from Nominatim), `--outlines` (take outlines from the extract).
- To start from nothing: `python -m geo.db --clear-cache`.

### Make a new database seed
With the database running, from the project folder:
```bash
docker compose exec -T db pg_dump -U palgis -d palgis --no-owner --no-privileges -t boundaries -t osm_fetch \
  -t facilities -t feature_fetch -t buildings -t roads | gzip -9 > db/seed/20_palgis_osm_cache.sql.gz
```
Keep each file under 50 MB (GitHub refuses files over 100 MB): split into `21_…`, `22_…` if needed.
Test it on an empty database before committing.

### Change the system prompt
Edit `agent/prompts.py` (rules are numbered). The prompt is part of the data version, so saved answers are
invalidated automatically. Run the evaluation afterwards.

### Add an interface text
Add the key to both `frontend/src/i18n/ar.ts` and `en.ts` (the build fails if they differ).

### Update the diagrams
Edit the Mermaid text in `docs/diagrams/*.md`, then export the images with
[mermaid-cli](https://github.com/mermaid-js/mermaid-cli) and the settings in `docs/diagrams/mermaid.json`
(natural size, wider labels). `mmdc` reads Markdown directly and writes one image per diagram:
```bash
npm install @mermaid-js/mermaid-cli           # in any folder outside the project
# optional: use your installed Chrome instead of downloading one
#   PUPPETEER_SKIP_DOWNLOAD=1 before install, and a puppeteer.json with {"executablePath": "<path to chrome>"} (-p puppeteer.json)
npx mmdc -i docs/diagrams/architecture.md -o docs/diagrams/img/architecture.png -c docs/diagrams/mermaid.json -s 2 -b white
```
Rename the outputs (`architecture-1.png`, …) to the names the pages use (`architecture_context.png`, …).
Keep Arabic out of the diagram labels: the image renderer draws mixed Arabic / English in the wrong order.

## 6. Troubleshooting (development)

| Problem | Cause / fix |
|---|---|
| Tests skipped "PostGIS not running" | `docker compose up -d db` |
| Answers come back instantly with ⚡ while testing a change | Saved answers: use Recompute, `SAVED_RESULTS=0`, or `python -m geo.db --clear-cache` |
| "Groq usage limit" all the time | The free daily token quota is used up (200,000 tokens per model); wait, or test with saved answers |
| A route says "network being prepared" | The routing network is built in the background after start (~20 s) |
| An MCP server shows "Error" | `python -m scripts.check_servers`; switch one off with `DISABLE_SERVERS` |
| Old data after pulling a new seed | The seed loads only into an empty volume: run `scripts.load_osm`, or `docker compose down -v` (**deletes the local database**) |

More start-up problems: [setup_guide.md](setup_guide.md#a-with-docker-recommended).


# OSM MCP server: tools and how PalGIS uses them

Server: `jagan-shanmugam/open-streetmap-mcp`, PyPI `osm-mcp-server` **0.1.1**, started as
`osm-mcp-server` (stdio). Tools were listed on first connection (`scripts/check_servers.py` prints them):

| Tool | Arguments | Used by PalGIS? |
|---|---|---|
| `geocode_address` | address | **Yes – place names in route questions** (`fastest_route`; only results inside Palestine are kept; Nominatim limited to Palestine is the fallback). Not for locality boundaries (they need `polygon_geojson=1`, which this tool does not request) |
| `reverse_geocode` | latitude, longitude | No |
| `find_nearby_places` | latitude, longitude, radius, categories, limit | No – nodes only, and it truncates to `limit` before filtering |
| `search_category` | category, min/max latitude/longitude, subcategories | **Yes – all facility lookups** |
| `find_schools_nearby` | latitude, longitude, radius, education_levels | No – also returns kindergartens/universities |
| `get_route_directions` | – | No – routes are computed in our own PostGIS with pgRouting (`geo/routing.py`), on the saved roads, so they work offline and the numbers come from SQL |
| `suggest_meeting_point`, `explore_area`, `analyze_commute`, `find_ev_charging_stations`, `analyze_neighborhood`, `find_parking_facilities` | – | No (out of scope) |

## Mapping our needs to real tools

| Our need | Call |
|---|---|
| Schools | `search_category(category="amenity", subcategories=["school"], bbox)` |
| Health facilities | `search_category("amenity", ["hospital","clinic","doctors"])` + `search_category("healthcare", ["centre"])` |
| Pharmacies | `search_category("amenity", ["pharmacy"])` |
| Parks and playgrounds | `search_category("leisure", ["park","playground"])` |
| Locality polygon | Nominatim directly in `geo/helpers.get_locality_boundary`, then named areas from the Geofabrik extract (`scripts.load_osm --outlines`); saved in `boundaries` |

All four categories are available. **Gap found:** `search_category` asks Overpass for nodes, ways and
relations with `out body`, which returns no coordinates for ways/relations, so it **drops every
facility mapped as an area** (common for schools and parks). We therefore use the allowed fallback
`geo/osm_fallback.py` for ways/relations (`out center bb`), merge with the server's points and
de-duplicate (same name within 100 m, or a point inside an area of the same type).

**Second gap (found 2026-12-04):** overpass-api.de now answers **406 Not Acceptable** to requests
without a User-Agent. osm-mcp-server 0.1.1 sends none and has the overpass-api.de address hard-coded,
so its `search_category` fails every time. Following the ERD's mitigation ("call Overpass from a small
helper"), `agent/osm_data.py` still asks the MCP server first, and when that call fails it takes the
points from `geo/osm_fallback.py` too. The helper sends our own User-Agent and tries several public
Overpass servers in turn (`OVERPASS_URLS` in `.env`; default: overpass-api.de, overpass.private.coffee,
maps.mail.ru), starting with the last one that worked, because the main server is often overloaded
(502 / timeouts). The tool log shows the source of each result («OSM MCP server + Overpass areas»,
«Overpass helper (the OSM MCP server failed)» or «PostGIS cache»). When OSM is switched **off**
(`"enabled": false` or `DISABLE_SERVERS=osm`), there is no fallback: the app says OSM is unavailable
(test question 20).

## Why the model does not call OSM tools directly

The raw OSM results include every OSM tag and can be thousands of tokens, which breaks Groq's
per-minute token limits and would tempt the model to count or measure itself. The agent's
analysis tools (`find_facilities`, `nearest_facilities`, `coverage_gap`, `facility_rates`,
`locality_report` in `agent/tools.py`) call `search_category` through the MCP client, cache the
results in PostGIS (tables `osm_fetch` + `facilities`), do all maths in PostGIS through `geo/helpers.py`,
and return a short summary to the model.
Every call still appears in the tool log.

## Usage policy

Nominatim: own User-Agent, ≤ 1 request/second, results cached (PostGIS table `boundaries`).
Overpass: own User-Agent, results saved in PostGIS (tables `osm_fetch` + `facilities`) and reused for 7 days for
any area inside a saved download; older saved data are used when OpenStreetMap cannot be reached.
`python -m scripts.load_osm` saves facilities and roads for all of Palestine from the Geofabrik extract (run it before a demo). Attribution
"© OpenStreetMap contributors" is always shown on the map and in the report.


# PalGIS Assistant – Reference

Exact facts to look up: tools, API, database, settings, commands and defaults.
For explanations, see the [system design](system_design.md).

Contents: [Tools](#1-tools-the-model-can-call) · [MCP servers](#2-mcp-servers) · [HTTP API](#3-http-api) ·
[Database](#4-database-tables) · [Data files](#5-data-files) · [Settings](#6-settings-env) ·
[Commands](#7-commands) · [Defaults](#8-defaults-and-fixed-values)

---

## 1. Tools the model can call

18 tools in total: 10 written by us, 6 PCBS tools and 2 ArcGIS tools. The ArcGIS tools are offered only when that
server starts. Every tool also takes an optional `reason` (one sentence: why this step is needed).

**Analysis tools** (`agent/tools.py`)

| Tool | Inputs | What it does |
|---|---|---|
| `set_study_area` | `locality_name` | Sets the study area to a locality (OSM outline, or an approximate 2 km circle) |
| `find_facilities` | `facility_type`, `radius_m?` | Lists and counts mapped facilities in the study area, draws them |
| `nearest_facilities` | `facility_type`, `n=3` | The n nearest facilities to the clicked point (or the locality centre), straight-line metres |
| `coverage_gap` | `facility_type?`, `distance_m?` | Parts of the area farther than the distance from every facility: dunams and %, drawn in red |
| `built_up` | `include` = both / buildings / roads | Building count and footprint (dunams, %), road length per class (km) |
| `buildings_near_road` | `distance_m=100`, `road_name?` | Buildings within a distance of a named road (or the route / nearest road) |
| `fastest_route` | `to_place?`, `from_place?`, `to_facility_type?` | Fastest driving route on mapped roads: km, estimated minutes, street list |
| `facility_rates` | `localities[]`, `facility_types?` | Facility counts and facilities per 1,000 residents; compares localities |
| `locality_report` | `locality_name?` | Builds the one-page locality report |
| `search_documents` | `query`, `municipality?`, `doc_type?` | Searches the regulations (calls the docs MCP server); returns cited passages |

`facility_type` is one of `schools`, `health`, `pharmacies`, `parks` (OSM tags in `geo/osm_fallback.py`).

**PCBS tools** (`pcbs_server/server.py`). Each returns `{status: "ok", value, unit, year, data_type, geography,
source_title, source_url}` or `{status: "not_available", reason, suggestion}`.

| Tool | What it does |
|---|---|
| `list_layers` | The layer catalogue (what data exists, coverage, source) |
| `find_locality` | Finds a locality by Arabic or English name; returns several if ambiguous |
| `get_population` | Population of a locality for a year 2017–2026 |
| `population_change` | Change between two years for one or more localities |
| `get_census_indicator` | 2017 census figure (governorate level): `pop_total`, `age_5_9`, `age_10_14`, `age_5_14_share` |
| `get_enrolment` | Basic-stage students per governorate and school year |

**ArcGIS tools** (`arcgis_server/server.py`, off while `GEOMOLG_LANDUSE_URL` is empty): `describe_landuse_layer`,
`landuse_at_point(lat, lon)`.

---

## 2. MCP servers

Configured in `mcp_servers.json`, started once by `agent/mcp_hub.py` (stdio). A server that fails to start, or does
not answer within 20 s, is marked unavailable. To switch a server off, set `"enabled": false` in `mcp_servers.json`
(e.g. to demo the "OSM unavailable" case) or use `DISABLE_SERVERS=osm,arcgis`.

| Server | Code | Tools | Given to the model |
|---|---|---|---|
| `osm` | PyPI `osm-mcp-server` 0.1.1 (not ours, see [osm_tools.md](osm_tools.md)) | `search_category` and others | No – used inside our tools |
| `pcbs` | `pcbs_server/` | 6 (above) | Yes, all |
| `docs` | `docs_server/` | `list_documents`, `search_documents`, `get_passage` | Through our `search_documents` wrapper |
| `arcgis` | `arcgis_server/` | 2 (above) | Yes, when running |

---

## 3. HTTP API

Base URL `http://localhost:8000`. Interactive documentation: `/docs`. Calls about a conversation (marked ●) need
the header `X-Session-Id: <uuid>`; the web app creates one per browser. `health`, `status`, `meta`, `documents` and
`passage` do not.

| Method | Path | Body / query | Purpose |
|---|---|---|---|
| GET | `/api/health` | – | `ok` (Docker health check) |
| GET | `/api/status` | – | Status of each MCP server, PostGIS and the Groq models |
| GET | `/api/meta` | – | Localities, facility types, server status, models |
| GET | `/api/state` ● | – | Current conversation: study area, map layers, table, chart, messages |
| POST | `/api/ask` ● | `{question, language, refresh}` | Ask a question; `refresh: true` = recompute instead of using a saved answer |
| POST | `/api/area/locality` ● | `{pcbs_code}` | Study area = a locality |
| POST | `/api/area/point` ● | `{lat, lon, radius_m?}` (50–5,000 m) | Study area = a clicked point with a radius |
| POST | `/api/area/polygon` ● | `{geometry}` | Study area = a polygon drawn on the map |
| POST | `/api/area/radius` ● | `{radius_m}` | Change the radius around the clicked point |
| POST | `/api/route/points` ● | `{start: [lat, lon], end: [lat, lon]}` | Remember route points A and B (`null` removes one) |
| POST | `/api/clear` ● | – | Clear the conversation: study area, messages, answer reports |
| POST | `/api/report` ● | `{language}` | Build the one-page report for the current locality |
| GET | `/api/report` ● | `lang` | Locality report page (HTML) |
| GET | `/api/report/answer/{id}` ● | `lang`, `ai=true`, `refresh=false` | Report of one answer (HTML); `ai=false` = data only, `refresh=true` = rewrite the text |
| GET | `/api/documents` | – | Indexed documents and the indexing report |
| GET | `/api/passage` | `doc_id`, `page` | Full text of one page (for citations) |

The exact request bodies are in `/docs` (generated from `backend/main.py`).

---

## 4. Database tables

PostgreSQL 17 + PostGIS 3.6 + pgRouting, database `palgis` (`geo/db.py` creates the tables). Open them in QGIS at
`localhost:5433`, user / password `palgis`.

| Table | Content | Rows now |
|---|---|---|
| `regions` | West Bank and Gaza outlines (`PS-WB`, `PS-GZ`) and 16 governorates | 18 |
| `boundaries` | Locality outlines (OSM) or approximate 2 km circles (`approximate = true`) | 459 (149 outlines) |
| `osm_fetch`, `facilities`, view `facilities_latest` | Facility downloads and points | schools 1,978 · health 801 · pharmacies 986 · parks 2,622 |
| `feature_fetch`, `roads`, `buildings` | Road and building downloads | 78,074 roads · 27,265 buildings (Ramallah & Al-Bireh) |
| `road_edges`, `road_nodes` | Routing network: roads cut at junctions, with length and time cost | 842,632 edges |
| `answer_cache` | Saved answers (key, data version, meaning, result, session changes, hits) | – |
| `step_cache` | Saved heavy steps | – |

The seed (`db/seed/*.sql.gz`) holds `boundaries`, `osm_fetch`, `facilities`, `feature_fetch`, `buildings` and `roads`. `regions` is loaded from `geo/data/palestine_regions.geojson` and the routing network is built by the app on start; the two cache tables start empty.

---

## 5. Data files

| File | Content |
|---|---|
| `pcbs_server/data/localities.csv` | 463 localities: PCBS code, Arabic / English name, other spellings, governorate, type, lat / lon |
| `pcbs_server/data/population.csv` | Population per locality, 2017–2026 (PCBS projections) |
| `pcbs_server/data/governorates.csv` | The 16 governorates |
| `pcbs_server/data/census_2017.csv` | Census 2017 indicators (Ramallah & Al-Bireh governorate) |
| `pcbs_server/data/enrolment.csv` | Basic-stage students per governorate |
| `pcbs_server/data/layer_catalogue.csv` | What each data layer is, its coverage and source |
| `pcbs_server/data/localities_review.csv` | 68 localities that could not be placed automatically (fill lat / lon to add them) |
| `geo/data/palestine_regions.geojson` | Governorate and region outlines |
| `docs_server/documents/catalogue.csv` + PDFs | The 6 indexed documents (5 MoLG regulations + Ramallah permit leaflet) |
| `tests/test_questions.csv`, `tests/results.csv` | The 45 evaluation questions and the latest results |

Where each dataset comes from, and its licence: [data_sources.md](data_sources.md).

---

## 6. Settings (`.env`)

Copy `.env.example` to `.env`. Only `GROQ_API_KEY` is required.

| Variable | Default | Meaning |
|---|---|---|
| `GROQ_API_KEY` | – | Groq key (keep it out of git) |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Main model (Groq retires models: `scripts.check_servers` tells you if one is gone) |
| `GROQ_FALLBACK_MODEL` | `openai/gpt-oss-20b` | Used once when the main model is rate-limited |
| `GROQ_CACHE_MODEL` | `openai/gpt-oss-20b` | Turns a question into its "meaning" for saved answers |
| `GROQ_REPORT_MODEL` | `qwen/qwen3.8-27b` | Writes answer reports and reads the map image, so it must accept images (`gpt-oss` cannot). If it fails, `GROQ_MODEL` writes the text without the image; then data only |
| `EMBED_MODEL` | `intfloat/multilingual-e5-base` | Embedding model for document search (`fake` in tests) |
| `DOCS_MIN_SIMILARITY` | `0.80` | Minimum similarity for a passage to count (calibrate with `scripts.calibrate_docs`) |
| `DATABASE_URL` | Docker sets it | `postgresql://palgis:palgis@localhost:5433/palgis` when running without Docker |
| `OVERPASS_URLS` | 3 public servers | Overpass servers for on-demand downloads, tried in order |
| `GEOFABRIK_URL` | Geofabrik "Israel and Palestine" extract | Source of the bulk OSM load |
| `SAVED_RESULTS` | `1` | `0` turns the answer and step caches off |
| `DISABLE_SERVERS` | empty | Comma-separated MCP servers to switch off |
| `GEOMOLG_LANDUSE_URL` | empty (in `mcp_servers.json` → `arcgis.env`) | ArcGIS land-use layer URL (`https://…/arcgis/rest/services/…/MapServer/0`); empty = off |
| `DOCS_INDEX_DIR`, `FRONTEND_DIST` | project folders | Where the search index and the built web app are |

---

## 7. Commands

Run from the project folder. With Docker, prefix Python commands with `docker compose run --rm app`.

| Task | Command |
|---|---|
| Start everything | `docker compose up --build` → <http://localhost:8000> |
| Stop | `Ctrl+C` or `docker compose down` (never `down -v` unless you want to delete the database) |
| Unit tests (offline) | `pytest` |
| Check servers, PostGIS and Groq models | `python -m scripts.check_servers` |
| Evaluation (45 questions → `tests/results.csv`) | `python -m scripts.run_eval` (`--only N1 N2`, `--model …`) |
| Ask from the command line | `python -m agent.cli "كم عدد الصيدليات في البيرة؟"` |
| Database status / clear saved OSM data and results | `python -m geo.db` / `python -m geo.db --clear-cache` |
| Load OSM facilities, roads, routing network (Geofabrik) | `python -m scripts.load_osm` (`--force`, `--buildings <governorate>`, `--boundaries`, `--outlines`) |
| Rebuild the PCBS locality files | `python -m scripts.prepare_localities` |
| Convert PCBS Excel to CSV | `python -m pcbs_server.prepare_data` |
| Download the MoLG PDFs and index them | `python -m scripts.download_documents` (`--force`, `--no-index`) |
| Rebuild the document index | `python -m docs_server.build_index` |
| Pick `DOCS_MIN_SIMILARITY` | `python -m scripts.calibrate_docs` |
| Web app development server | `cd frontend && npm run dev` → <http://localhost:5173> |
| Type check + build / lint the web app | `npm run build` / `npm run lint` |

---

## 8. Defaults and fixed values

| Item | Value |
|---|---|
| Coverage-gap distance | health 1,000 m · schools, pharmacies, parks 500 m (straight line) |
| Population year | 2026 (latest PCBS projection) |
| Fallback locality boundary | 2 km circle around the PCBS centre, labelled approximate |
| Measurement CRS / display CRS | EPSG:32636 / EPSG:4326 · 1 dunam = 1,000 m² |
| Model settings | temperature 0, max 6 tool calls per question, last 4 turns of history |
| MCP call timeout | 20 s |
| Saved results and OSM downloads | kept 7 days |
| Sessions | in memory, forgotten after 12 hours unused |
| Route speeds (km/h) | motorway 90 · trunk 70 · primary 55 · secondary 45 · tertiary 35 · unclassified 30 · residential 25 · service 15 · living street 10 · other 25 |


# Setup guide

## A. With Docker (recommended)

1. Install Docker Desktop (Windows/Mac) or Docker Engine + compose plugin (Linux).
   On Windows, Docker Desktop must be running (whale icon in the tray).
2. In the project folder: copy `.env.example` to `.env` and put your Groq key in it.
3. `docker compose up --build` → open <http://localhost:8000> (API documentation at `/docs`).
   This starts the PostGIS database (`db`) and the app (`app`); the app waits until the database is ready.
4. Optional, once: download and index the regulation PDFs:
   `docker compose run --rm app python -m scripts.download_documents`

Troubleshooting

| Symptom | Fix |
|---|---|
| `port is already allocated` | another app uses 8000: change `"8000:8000"` to `"8080:8000"` in `docker-compose.yml` and open :8080. If it is the database port 5433, change `"127.0.0.1:5433:5432"` to another free host port (and `DATABASE_URL` in `.env` if you run without Docker) |
| "PostGIS is not reachable" / «قاعدة البيانات المكانية غير متاحة» | the `db` container is not running: `docker compose up -d db`, then check with `docker compose run --rm app python -m geo.db` |
| Answer says GROQ_API_KEY is missing | create `.env` (not `.env.example`) and restart: `docker compose up` |
| "Groq rate limit" message | Groq's free tier allows about 8,000 tokens per minute and 200,000 tokens per day per model. The app retries 3 times, then switches once to the fallback model. A per-minute limit clears in a minute; a used-up daily quota resets the next day (saved ⚡ answers still work) |
| Map is grey | the browser needs internet for map tiles and the Leaflet library |
| `osm: error` in "حالة الخوادم" | the OSM server could not start; other features still work. Run `scripts.check_servers` |
| Building questions outside Ramallah & Al-Bireh are slow the first time | buildings there are downloaded on demand from public Overpass and then saved for 7 days. Preload a governorate with `scripts.load_osm --buildings <governorate>` and ask the demo questions once before the demo |
| Ran an older version before: no data outside Ramallah, or no routes | the seed is loaded only into an EMPTY database volume, so your old one was kept. Either `docker compose run --rm app python -m scripts.load_osm` (downloads the OSM extract, a few minutes), or `docker compose down -v` then `docker compose up --build` (**deletes your local database**, which only holds downloaded map data and saved answers) |
| Need to reset cached OSM data | `docker compose run --rm app python -m geo.db --clear-cache` (or delete everything, database included: `docker compose down -v`) |

## B. Without Docker (Windows or Linux)

Requires **Python 3.13** (the OSM MCP server needs ≥ 3.13), **Node.js 22+** (to build the React app)
and the PostGIS database. The easiest way is
to run only the database in Docker: `docker compose up -d db` (it listens on `localhost:5433`).
`DATABASE_URL` in `.env` already points there.

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate        Linux/Mac:  source .venv/bin/activate
pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
copy .env.example .env     # Linux: cp .env.example .env   – then add your key
cd frontend && npm install && npm run build && cd ..   # builds frontend/dist, served by the backend
python scripts/start.py    # backend + app on http://localhost:8000
```
While changing the interface, use `cd frontend && npm run dev` instead (http://localhost:5173, live reload).

Run tests with `pytest`. Run every other script with `python -m scripts.<name>` from the project folder.

## C. Looking at the data in QGIS

*Layer → Add Layer → Add PostGIS Layers → New*: host `localhost`, port `5433`, database `palgis`,
user `palgis`, password `palgis`. Add `boundaries` (locality polygons), `facilities_latest`
(mapped facilities), `buildings`, `roads` and `road_edges` (the routing network). Use QGIS's *Measure line* tool to
check distances from the app (ERD N3); measure areas in EPSG:32636 (set the project CRS to WGS 84 / UTM zone 36N).

## D. Testing a custom MCP server with MCP Inspector

```bash
npx @modelcontextprotocol/inspector python -m pcbs_server.server
npx @modelcontextprotocol/inspector python -m docs_server.server
```
(Run from the project folder, with the virtual environment active. Needs Node.js.)

## E. Demo checklist

1. No yellow SAMPLE banner (all PCBS rows are official).
2. `scripts.check_servers` passes.
3. The seeded database already has the OSM data. For buildings in another governorate run
   `docker compose run --rm app python -m scripts.load_osm --buildings <governorate>`. Then ask the demo questions
   once before presenting (`demo_questions.txt`): they are saved and come back instantly (⚡).
4. Demo (build prompt §14): report on Ramallah with 1 km health gap → «غيّر المسافة إلى 800 متر» →
   «قارن مع البيرة» → «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟» → open the cited page → «📄 التقرير».


# PalGIS Assistant – System design

This document explains **how the system is built and why**. It follows a shortened
[arc42](https://arc42.org/overview) template; the diagrams use the [C4 model](https://c4model.com/).
Editable diagram sources: [`diagrams/architecture.md`](diagrams/architecture.md), [`diagrams/sequence.md`](diagrams/sequence.md).

Contents: [1 Goals](#1-introduction-and-goals) · [2 Constraints](#2-constraints) · [3 Context](#3-context-and-scope) ·
[4 Solution strategy](#4-solution-strategy) · [5 Building blocks](#5-building-blocks) · [6 Runtime](#6-runtime-view) ·
[7 Deployment](#7-deployment-view) · [8 Cross-cutting concepts](#8-cross-cutting-concepts) ·
[9 Decisions](#9-architecture-decisions) · [10 Quality and evaluation](#10-quality-and-evaluation) ·
[11 Risks and limitations](#11-risks-limitations-and-technical-debt) · [12 Glossary](#12-glossary)

---

## 1. Introduction and goals

**What it is.** A bilingual (Arabic / English) AI assistant that answers spatial planning questions about
Palestinian localities. The user asks in plain language («كم عدد المدارس في نابلس؟», "Which parts of Jenin are more
than 1 km from a health centre?"), and gets a short answer, an interactive map, a table or chart, the sources, every
step taken with the reason for it, and a printable one-page report.

**Who it is for.** Municipal planners and decision makers without GIS skills.

**Coverage.** The West Bank and the Gaza Strip: 463 PCBS localities in 16 governorates (East Jerusalem J1 is not
included; see [§11](#11-risks-limitations-and-technical-debt)).

**Main capabilities**

| Capability | Example question |
|---|---|
| Facilities in an area (schools, health, pharmacies, parks) | «كم عدد الصيدليات في جنين؟» |
| Nearest facilities to a point | "Nearest pharmacy to this point" (after clicking the map) |
| Coverage gap (areas too far from a facility) | «حدد المناطق في رام الله التي تبعد أكثر من 1 كم عن أقرب مركز صحي» |
| Population, change, census, enrolment (PCBS) | "How did the population of Hebron change from 2017 to 2026?" |
| Facilities per 1,000 residents, comparisons | «قارن عدد المدارس لكل 1000 نسمة بين نابلس وجنين» |
| Buildings and roads (counts, footprint, lengths) | «كم مبنى يقع ضمن 100 م من شارع الإرسال؟» |
| Fastest driving route | "Fastest route from Nablus to Ramallah" |
| Rules and regulations (cited from official PDFs) | «ما هي الارتدادات المطلوبة في منطقة سكن أ؟» |
| One-page locality report and per-answer report | «أعطني تقريراً عن بيت لحم» |

**Quality goals (top 3)**

1. **Trustworthy numbers.** Every figure comes from code or a source, never from the language model, and is traceable.
2. **Understandable.** Every answer shows its steps and why each one was needed; the code is readable by beginners.
3. **Robust.** If OpenStreetMap, GeoMOLG or Groq fails, the app explains it clearly in the user's language and keeps working.

---

## 2. Constraints

| Constraint | Consequence |
|---|---|
| University project: 3 students, little GIS experience, 2-week deadline | Simple code, short functions, no clever abstractions |
| Free / open services only | Groq free tier (rate limits), OpenStreetMap, PCBS public tables |
| Groq free tier: ~8,000 tokens/min and 200,000 tokens/day per model | Saved results, a fallback model, short tool summaries |
| Must run on a student laptop with one command | Docker Compose, two containers, database seeded on first start |
| Arabic is the main language | RTL interface, Arabic document search, bilingual messages everywhere |
| Out of scope | Parcels, walking / transit routing, live traffic, checkpoints, neighbourhoods, user accounts, data editing |

---

## 3. Context and scope

![System context](diagrams/img/architecture_context.png)

| Neighbour | What is exchanged | When |
|---|---|---|
| User (browser) | Questions, map selections → answers, maps, tables, reports | Every request |
| Groq API | Prompts and tool schemas → tool calls and answer text; map image → report text | Every new question / report |
| OpenStreetMap | Facilities, roads, buildings, outlines, place names | Bulk load from the Geofabrik extract; on-demand Overpass / Nominatim |
| PCBS | Population projections 2017–2026, census 2017, enrolment | Downloaded once into CSV files |
| Ministry of Local Government | Building regulations (PDF) | Downloaded once and indexed |
| GeoMOLG ArcGIS | Master-plan land use at a point | Optional; switched off (no public URL) |

---

## 4. Solution strategy

| Problem | Approach |
|---|---|
| Understand free-form Arabic / English questions | An LLM **agent** (LangChain `create_agent` + Groq `gpt-oss-120b`) chooses among 18 tools |
| Correct numbers | The model never computes: tools run tested SQL in **PostGIS**, measured in EPSG:32636 (metres) |
| Connect different data sources the same way | **MCP servers** for PCBS, documents, OSM and ArcGIS, started once and kept open |
| Answer rules questions without inventing | **Hybrid RAG** (vectors + BM25) over the official PDFs; answers cite title, page and article |
| Driving routes | **pgRouting** on the OSM road network (Dijkstra, time cost from speed per road class) |
| Slow / limited LLM and APIs | **Saved results** (answer cache by meaning + step cache), data saved in PostGIS, fallback model |
| Explainability | A **tool log** with a reason for every step, shown in the chat and the report |

---

## 5. Building blocks

![Containers](diagrams/img/architecture_containers.png)

| Block | Folder / file | Responsibility | Owner |
|---|---|---|---|
| Web app | `frontend/` | React + TypeScript SPA: chat, Leaflet map and drawing, tables, charts, report and documents pages, AR/EN | Student C |
| Backend API | `backend/main.py`, `backend/sessions.py` | FastAPI endpoints, per-user sessions, answer snapshots | Student C |
| Reports | `backend/report.py`, `backend/answer_report.py`, `backend/ai_report.py` | Locality report, per-answer report, AI-written report text with number check | Student C |
| Agent | `agent/agent.py`, `agent/prompts.py` | Runs the model with the tools, fallback model, error messages | Student A |
| Analysis tools | `agent/tools.py` | The 10 tools we wrote (study area, facilities, gap, route, …) | Student A |
| Saved results | `agent/answer_cache.py`, `agent/step_cache.py` | Answer cache by meaning, cache of heavy SQL steps | Student A |
| Tool log and reasons | `agent/tool_log.py`, `agent/tool_reasons.py` | Logs each step with its reason, in both languages | Student A |
| MCP hub | `agent/mcp_hub.py`, `mcp_servers.json` | Starts the 4 MCP servers once and keeps their sessions open | Student A |
| OSM data access | `agent/osm_data.py`, `agent/built_data.py` | Facilities, buildings and roads, saved in PostGIS | Student A |
| Spatial library | `geo/helpers.py`, `geo/routing.py`, `geo/palestine.py`, `geo/db.py` | Spatial SQL, routing, Palestine outline, tables | Student A |
| OSM downloads | `geo/osm_extract.py`, `geo/osm_fallback.py`, `scripts/load_osm.py` | Geofabrik extract (bulk), Overpass (on demand) | Student A |
| PCBS server | `pcbs_server/` | 6 MCP tools over the PCBS CSV files | Student B |
| Documents server | `docs_server/` | PDF indexing and hybrid search (3 MCP tools) | Student B |
| ArcGIS server | `arcgis_server/` | 2 MCP tools for GeoMOLG land use (off) | Student A |
| Database | `db/` | PostgreSQL 17 + PostGIS 3.6 + pgRouting image and seed data | Student A |

The full list of tools, endpoints and tables is in the [reference](reference.md).

---

## 6. Runtime view

### 6.1 Asking a question (`POST /api/ask`)

![Asking a question](diagrams/img/sequence_ask.png)

1. The web app sends the question, the interface language and the session id.
2. A small model call turns the question into a fixed "meaning" (task, places, facility types, numbers). Code turns
   places into PCBS codes and builds a key. If the same key was answered in the last 7 days, the saved answer is
   returned at once (no tools, no big model), marked ⚡ with a «إعادة الحساب» (Recompute) button.
3. Otherwise the main model receives the system prompt, the last 4 turns, the question and the tool schemas.
   It calls tools (at most 6), each with a short reason. PCBS tools go straight to the PCBS MCP server; the analysis
   tools run spatial SQL in PostGIS and download OSM data only when it is not saved yet.
4. Tools return short JSON summaries to the model and put the map layers, tables and charts in the session.
5. The model writes the answer in the user's language. If it is worth saving (no error, no failed step, no question
   back to the user), it is stored. The backend keeps a snapshot for the answer's report.

### 6.2 The answer report (`GET /api/report/answer/{id}`)

![Answer report](diagrams/img/sequence_report.png)

A vision model writes the title, summary, findings and up to 3 recommendations from the question, the answer, the
tool results and the map image. `check_numbers` removes every sentence containing a number that is not in those
inputs. If the model fails, the report shows the data only. The user prints it or saves it as PDF.

### 6.3 Failure behaviour

| Failure | What the user sees |
|---|---|
| Groq rate limit on the main model | ⏳ notice; the question is answered by the fallback model |
| Both models limited | ⚠️ "Groq usage limit reached, wait a minute" (in the user's language) |
| An MCP server does not start or answer in 20 s | That server is marked unavailable in the status panel; the rest works |
| OpenStreetMap unreachable | An older saved download is used and its date is given; otherwise a clear message |
| PostGIS down | Banner «قاعدة البيانات المكانية غير متاحة» / "The spatial database is not available" |
| Place not found / ambiguous | The assistant asks which locality is meant |

---

## 7. Deployment view

```
Laptop (Docker Desktop)
├── container db    palgis-db         PostgreSQL 17 + PostGIS 3.6 + pgRouting   host port 127.0.0.1:5433
│     volume pg-data                  (seeded from db/seed/*.sql.gz on first start)
└── container app   palgis-assistant  Python 3.13: FastAPI + built React app + agent + 4 MCP servers (stdio)
      port 8000                       http://localhost:8000  (API docs: /docs)
      volumes  .:/app (project folder), hf-models (embedding model), docs-index (search index)
```

- `docker compose up --build` builds both images; the app waits until the database is healthy.
- On first start with an empty volume, the database loads the seed (`db/seed/`): locality outlines, facilities and
  roads for all of Palestine, and buildings for Ramallah & Al-Bireh. The app then loads the governorate outlines
  from `geo/data/` and builds the routing network in the background (about 20 s); route questions asked before that
  get a "road network is being prepared" message.
- The Groq key is read from `.env` (never committed). The app is meant for local use; it has no login.

---

## 8. Cross-cutting concepts

### 8.1 Coordinates and measurement
Geometry is stored in EPSG:4326 (longitude / latitude) and **measured in EPSG:32636** (UTM zone 36N, metres) with
`ST_Transform`. 1 dunam = 1,000 m². In Python, geometries are GeoJSON dicts; all geometry work is SQL in PostGIS.

### 8.2 Numbers come from code, not from the model
The model chooses tools and words. Counts, areas, distances, rates and percentages come from tools and SQL. Report
text written by the model is checked by `check_numbers` (sentences with unknown numbers are removed).

### 8.3 Rules answers only from retrieved passages
Rules questions use `search_documents` (hybrid: ChromaDB vectors with `multilingual-e5-base` + BM25 with light
Arabic stemming, merged by reciprocal-rank fusion). Answers cite «(المصدر: العنوان، صفحة …، المادة …)». If nothing
relevant is found (similarity below `DOCS_MIN_SIMILARITY`), the assistant says so instead of guessing.

### 8.4 Data honesty
- OSM results are called "mapped facilities" (المرافق المسجّلة على الخريطة): "not found" does not mean "does not exist".
- PCBS figures carry their year, type (census / projection / administrative) and source. Gaza figures are pre-war projections.
- Sample rows (if any) are labelled, and the interface shows a warning banner.
- Localities without an OSM outline use a 2 km circle around the PCBS centre, labelled "approximate".

### 8.5 Two languages
Every interface text is in `frontend/src/i18n/ar.ts` and `en.ts` (type-checked to match); every fixed backend message
exists in both languages. The answer language follows the question. Arabic is right-to-left.

### 8.6 Explainability (steps and reasons)
Every tool the model can call has an optional `reason` argument. Each logged step stores the model's reason and a
fixed bilingual explanation from `agent/tool_reasons.py`. The chat shows them under «كيف حصلنا على هذه النتيجة؟»
("How did we get this result?") with a «لماذا؟» (Why?) column; the answer report repeats them.

### 8.7 Saved results
| Cache | Key | Kept | Notes |
|---|---|---|---|
| Answer cache (`answer_cache` table) | SHA-256 of the question's meaning (task, kind of answer, PCBS codes, facility types, numbers), plus the map selection when the answer can depend on it, plus the language | 7 days | Invalidated when data, catalogue, system prompt, tools or `CACHE_VERSION` change; shared by all users |
| Step cache (`step_cache` table) | Step name + inputs + dates of the OSM downloads used | 7 days | Coverage gap, built-up, buildings near road, fastest route |
| OSM downloads (`osm_fetch`, `feature_fetch`) | Bounding box (any saved box that covers it) | 7 days | Older copy used if OSM is unreachable |

`SAVED_RESULTS=0` turns the two result caches off. `python -m geo.db --clear-cache` empties them.

### 8.8 Privacy and security
- No user accounts. Each browser gets a random session id (`X-Session-Id`); conversations live in memory and are
  forgotten after 12 hours unused.
- Sent to Groq: the question, the last 4 questions and answers, short tool summaries, and (for reports) the map image.
  No personal data is needed to use the system.
- The API key lives only in `.env` (git-ignored). The database password is a local development password, and the
  database port is bound to `127.0.0.1`.
- The model cannot run SQL: tools use fixed, parameterised queries.

---

## 9. Architecture decisions

| # | Decision | Alternatives considered | Why |
|---|---|---|---|
| D1 | LLM agent with tools; the model never computes | Let the model answer directly | Numbers must be correct and traceable |
| D2 | PostGIS for all geometry (since 2026-12-03) | Shapely / GeoPandas in Python | One engine, exact metric measurement, needed by pgRouting |
| D3 | MCP for data sources | Direct function calls | One protocol for ready-made and own servers; failures isolated |
| D4 | Reuse the existing `osm-mcp-server` | Write our own OSM server | Required by the brief; less code |
| D5 | Bulk OSM load from the Geofabrik extract (2026-12-08) | Tiled Overpass downloads | Overpass cut busy answers short (lost about half the schools); the extract is complete and takes ~2 min |
| D6 | pgRouting, fastest driving route (2026-12-05) | External routing API | Works offline on our data; we can state the limits |
| D7 | Groq `gpt-oss-120b`, fallback `gpt-oss-20b`, temperature 0 | Paid APIs, local models | Free, fast, good tool calling |
| D8 | Hybrid RAG (vectors + BM25) | Vectors only | Arabic legal terms and article numbers match better with keywords |
| D9 | Answer cache by meaning, exact key only | Similarity search over questions | A wrong reuse is worse than recomputing |
| D10 | Docker Compose with a seeded database | Manual install | One command on any laptop |
| D11 | Our own small read-only ArcGIS MCP server | An existing one | No established open-source ArcGIS REST MCP server was found |
| D12 | Overpass fallback next to `osm-mcp-server` | MCP server only | Its `search_category` drops features mapped as areas and gets HTTP 406 (no User-Agent); see [osm_tools.md](osm_tools.md) |

---

## 10. Quality and evaluation

| Check | How | Result |
|---|---|---|
| Unit tests | `pytest`: fake LLM, fake OSM, fake embeddings, real PostGIS | 104 tests, all passing |
| Tool choice | `scripts/run_eval.py`: 45 questions in 10 categories (`tests/test_questions.csv`) | 42/45 (93%) used the expected tool; target ≥ 85% |
| Numbers | Expected values from separate SQL queries (EPSG:32636); QGIS check planned | Examples: 11 schools within 500 m of the test point; Ramallah health gap 2,868 dunams = 12.8% at 1,000 m |
| Report text | `check_numbers` removes sentences with numbers not in the inputs | Automatic, on every report |

The 3 misses: D6 (a nonsense rules question answered "no documents" without searching), 23 (land use: the layer is
off, the model listed layers instead of querying the point – the answer was still correct), N2 (Hebron was
ambiguous, the model asked a question back while on the rate-limited fallback model). Results: `tests/results.csv`.

---

## 11. Risks, limitations and technical debt

| Item | Effect | Mitigation / next step |
|---|---|---|
| OSM completeness | Counts are "mapped facilities"; Gaza data may be out of date | Stated in every answer |
| Locality outlines | 310 of 459 localities use a 2 km circle (no OSM outline) | Labelled "approximate"; add official PCBS boundaries |
| 68 localities without a map point | Not in the locality list | Fill lat/lon in `pcbs_server/data/localities_review.csv` and re-run |
| Census 2017 | Only Ramallah & Al-Bireh governorate | Add other governorates' tables |
| East Jerusalem (J1) | Not covered | Not in PCBS locality tables or OSM governorate outlines |
| "Best place to build" | Based only on distance to existing facilities (coverage gap); no land use, slope, price or ownership | Stated in the answer; add GeoMOLG land use and population density later |
| Routing | Estimated times, no traffic, one-way streets and checkpoints ignored, Gaza ↔ West Bank refused | Stated in every route answer |
| GeoMOLG land use | Server built, switched off | Set `GEOMOLG_LANDUSE_URL` when a public service is available |
| Groq free tier | About 10–20 new questions per day per model at heavy use | Saved results; shorter prompt; paid tier |
| Temperature 0 | Reduces but does not remove variation in wording | Saved results give identical repeat answers |
| Sessions in memory | Lost on restart; single server | Fine for a local demo |

---

## 12. Glossary

| Term | Meaning |
|---|---|
| Agent | The LLM plus the tools it can call in a loop until it can answer |
| Coverage gap | Part of a study area farther than a set straight-line distance from every mapped facility |
| Dunam (دونم) | 1,000 m² |
| EPSG:4326 / EPSG:32636 | Longitude/latitude (storage, display) / UTM zone 36N in metres (measurement) |
| Locality (تجمع) | A PCBS statistical locality: city, town, village or refugee camp |
| MCP | Model Context Protocol: a standard way to expose tools to an LLM application |
| PCBS code | The Palestinian Central Bureau of Statistics identifier of a locality |
| pgRouting | PostgreSQL extension for shortest / fastest path on a road network |
| RAG | Retrieval-augmented generation: search documents, then answer from the passages found |
| RRF | Reciprocal-rank fusion: merges the vector and keyword search rankings |
| Study area (منطقة الدراسة) | The area an analysis runs on: a locality, a clicked point with a radius, or a drawn polygon |
| Saved result (⚡) | An answer reused from the answer cache instead of running the tools again |


# Build prompt — PalGIS Assistant: new React UI

## 1. Your role and how to work

You are a senior frontend engineer and product designer. Rebuild the PalGIS Assistant web UI in
`frontend/` into a polished, comprehensive, professional GIS decision-support interface. The
current UI works but looks like a basic prototype (see Section 3).

Before writing any code:
1. Read `CLAUDE.md`, `README.md`, `backend/main.py`, `backend/report.py`, `frontend/src/types.ts`,
   `frontend/src/api.ts`, `frontend/src/i18n.ts` and every file in `frontend/src/components/`.
2. Run the app (`docker compose up --build`, then http://localhost:8000) and click through every page.
3. Write a short plan: the component tree, the new libraries and why, and any backend change you
   need. **Stop and show me the plan before building.**

Then work in the phases in Section 10. After each phase, stop and report: what you built, how to
see it, screenshots if you can take them, and any assumptions. If something here is unclear or
conflicts with the existing code, say so and propose the simplest option. Do not silently invent
behaviour.

The team is three university students who must understand and present this code. Prefer clear,
well-named components and plain hooks over clever abstractions. Comment anything non-obvious.

---

## 2. Project context (do not change these)

- **Backend:** FastAPI in `backend/main.py`, served on port 8000. It also serves the built React app.
  Every request sends an `X-Session-Id` header (a random id the browser keeps).
  Endpoints: `GET /api/meta`, `GET /api/state`, `POST /api/ask`, `POST /api/area/locality|point|polygon|radius`,
  `POST /api/clear`, `POST /api/report`, `GET /api/report?lang=`, `GET /api/documents`, `GET /api/passage`, `GET /api/health`.
- **Keep the API contract.** Reuse the existing request and response shapes. You may add small,
  backward-compatible backend changes only if the UI truly needs them (for example a streaming
  endpoint or an extra field). List each one in your plan, and keep the existing tests passing.
- **Data rules the UI must respect** (from `CLAUDE.md`):
    - Never show SAMPLE PCBS data as official. Keep a clear but tasteful sample-data warning
      everywhere figures appear (header badge, report, stat cards).
    - OSM facilities are always "mapped facilities" (المرافق المسجّلة على الخريطة) that may be incomplete.
    - Every figure shows its source, year and type (census / projection / governorate-level).
    - Document answers show citations (title, page, article), and the user can open the full page text.
    - "© OpenStreetMap contributors" is always visible on the map and in the report.
    - The UI never crashes. Server down, rate limit (429), timeout and network errors all show a clear
      message in the current language, and the rest of the app keeps working.
- **Languages:** Arabic (default, right-to-left) and English (left-to-right), switchable at any time.
  Arabic is the primary audience. Design it RTL-first, then check LTR.
- **Pilot scope:** Ramallah and Al-Bireh only. Facility types: schools, health, pharmacies, parks/playgrounds.
  Do not add features outside the existing scope (no accounts, no data editing, no routing).

---

## 3. Problems in the current UI (fix all of them)

From the current screens:
1. Generic look: plain white cards, default spacing, weak typography and hierarchy; it reads as a demo.
2. The answer text shows raw model citation markers like `【locality_report】`. Strip any
   `【…】` / `[tool_name]` markers before rendering. Better still, turn tool references into small
   "source" chips linked to the tool log.
3. Answers are walls of text. Key numbers are not visually separated from the explanation.
4. The map, the table and the answer are not linked: clicking a table row or a facility in the
   answer does nothing on the map, and the reverse.
5. The table under the map is long and unstructured: no search, no filter by type, no sorting
   indicators, no paging, and there are duplicate-looking names.
6. The report page is an iframe-like block with a long scroll, small type, and a list of
   "184 more facilities" text. The map and chart in the report are static images with weak styling.
7. The study area is only a small caption line. The user cannot easily see or change what area,
   radius or drawn polygon is active.
8. The "Send" button looks disabled. There is no keyboard hint, no "thinking" state showing which
   tools are running, and no way to stop or retry.
9. The tool log («كيف حصلنا على هذه النتيجة؟») is a plain table. It is the project's core
   transparency feature and deserves a clear, readable timeline.
10. The legend covers part of the map. Layer visibility is only in the sidebar, far from the map.
11. No real empty states, loading skeletons, or error states. Server status is hidden in a collapsed panel.
12. It does not work well on narrow screens (laptops at 1280 px, tablets).

---

## 4. Design direction

- **Feel:** a modern, calm, trustworthy government/GIS analytics tool. Think of a clean planning
  dashboard: generous whitespace, clear hierarchy, restrained colour, data first.
- **Brand palette:** a deep blue primary (keep close to the current `#1f5fbf`), neutral greys,
  and semantic colours used consistently everywhere: schools blue, health red, pharmacies green,
  parks dark green, coverage gap red, served area translucent green, warnings amber.
  All text meets WCAG AA contrast.
- **Typography:** an Arabic-first font pair, for example IBM Plex Sans Arabic or Noto Kufi Arabic for
  headings and Noto Naskh Arabic or IBM Plex Sans Arabic for body, with Latin fallbacks. Self-host the
  fonts (from npm `@fontsource/...`), so the app does not depend on Google Fonts at runtime. Use
  tabular figures for numbers.
- **Numbers:** format with `Intl.NumberFormat` for the current locale (`ar-PS` or `en`). Let the
  team choose Arabic-Indic (٤٧٬٠٢١) or Western digits in Arabic mode with a single setting;
  default to Western digits.
- Light theme first. A dark theme is a nice-to-have (Phase 6), not required.

### Suggested stack additions (justify in your plan; change if you have a better simple option)
- **Tailwind CSS v4** with logical properties (`ms-`, `me-`, `ps-`, `pe-`, `start-`, `end-`), so RTL
  and LTR work without duplicate styles.
- **shadcn/ui** (Radix primitives) for accessible dialogs, sheets, tabs, tooltips, dropdowns, toasts,
  command palette. Copy only the components you use.
- **lucide-react** for icons.
- **TanStack Query** for server state (meta, state, documents), with retries and loading/error states.
- **TanStack Table** for the data table (sorting, filtering, paging, column visibility).
- Keep **react-leaflet**, **leaflet-geoman** and **Recharts** unless you have a strong reason to switch.
- **Vitest + React Testing Library** for unit tests, and **Playwright** for one end-to-end smoke test.

---

## 5. Layout

### App shell
- **Top bar:** logo and name, a page switcher (Assistant · Report · Documents), the active study area
  as a clickable chip (opens the study-area panel), a sample-data badge (amber, with a tooltip
  explaining), a server-status indicator (green/amber/red dot with a popover listing each MCP server,
  the database and the Groq model), and the language toggle.
- **Assistant page, desktop (≥ 1280 px):** three regions. The chat panel is on the start side
  (right in Arabic), about 420–480 px wide and resizable. The map fills the rest. A results drawer
  sits at the bottom of the map area and can be collapsed, half-open or full-height.
- **Tablet and laptop (768–1279 px):** chat and map side by side with a narrower chat; results
  drawer as tabs.
- **Narrow (< 768 px):** tabs or a segmented control for Chat / Map / Results; the composer stays
  fixed at the bottom.
- The left sidebar from the current UI goes away. Its controls move to where they are used:
  locality, radius and drawing go to the study-area panel; facility types go to the map layer control;
  report and clear go to the chat header.

---

## 6. Features by area

### 6.1 Study-area panel (a popover or side sheet)
- Three modes, as a segmented control: **Locality** (searchable combobox of localities with Arabic
  and English names and governorate), **Point + radius** (instructions, current coordinates, radius
  slider with number input, 50–5000 m), **Draw area** (start drawing, clear, area in dunams).
- Show the boundary source and an "approximate boundary" badge when it applies.
- Changing the area calls the existing `/api/area/*` endpoints and updates the map immediately.

### 6.2 Chat
- Message bubbles with clear user vs. assistant styling, timestamps and the model used.
- Assistant answers render Markdown safely (no raw HTML). Strip raw citation markers (Section 3.2).
- **Key figures card:** when an answer's view includes figures (population, counts, rates, gap %),
  show them as compact stat chips above or below the text, each with its source and year in a tooltip.
- **Citations ("المصادر"):** compact chips with title, page and article. Clicking one opens a side
  sheet with the full page text (from `/api/passage`), the cited passage highlighted, and the source link.
- **"How did we get this result?":** a collapsible vertical timeline. Each step shows an icon per
  server (OSM, PCBS, Docs, ArcGIS, PostGIS/helpers), the tool name in plain language, the inputs,
  a one-line result, and the duration. Show the total time and number of tool calls.
- **Composer:** auto-growing textarea, Enter to send, Shift+Enter for a new line, a clearly
  enabled Send button, a character limit hint, and a "Stop" button while waiting (cancel the
  request on the client).
- **Waiting state:** a typing indicator with rotating friendly status lines ("reading the population
  tables…", "finding mapped health facilities…"). If you add a streaming endpoint (see Phase 5),
  show the real tool calls live as they happen.
- **Message actions:** copy answer, retry, "show on map" (re-applies that answer's layers), and
  "open report" when `has_report` is true.
- **Notices** (rate limit / fallback model / source unavailable) as inline callouts, not plain text.
- **Example questions** on first load: a grid of cards grouped by Facilities, Statistics,
  Combined analysis and Rules documents, each with an icon. Clicking one sends it. Questions that
  need a point say so and switch the map to point mode.
- **Follow-up suggestion chips** after an answer (e.g. «غيّر المسافة إلى 800 متر», «قارن مع البيرة»,
  «أعطني تقريراً»), chosen from simple rules on the last tools used. No extra LLM calls.

### 6.3 Map
- Basemap switcher: OSM standard, a light/grey basemap, and satellite if a free no-key source exists
  (otherwise skip satellite and say so). Always keep "© OpenStreetMap contributors".
- Layers: study area (outline), served area (translucent green), coverage gap (red, hatched or
  semi-transparent), facility markers by type. A compact, collapsible **layer and legend control** on
  the map with toggles and counts per layer, which replaces the sidebar checkboxes.
- **Markers:** custom SVG pins per facility type (not default Leaflet icons). Cluster markers when
  zoomed out (`react-leaflet-cluster` or similar). Hover shows the name; click opens a styled popup:
  name (Arabic and English when available), type, distance, and the OSM id as a link to openstreetmap.org.
- **Linking:** hovering or selecting a table row highlights and pans to the marker; clicking a marker
  highlights its table row. Facilities named in an answer can be clicked to fly to them.
- Click to set a point (with a crosshair cursor in point mode), draw polygons with geoman, a radius
  circle preview, a scale bar, zoom-to-study-area and zoom-to-results buttons, and a full-screen toggle.
- Fit bounds to the new results after every answer, with a smooth animation.
- Gap layer tooltip: gap area in dunams and % of the study area, and the distance used.

### 6.4 Results drawer (bottom of the map)
Tabs, each with a count badge:
- **Facilities:** TanStack Table with search, type filter chips, sortable columns (name, type,
  category, distance), paging or virtual scrolling, column visibility, CSV export with an Arabic-safe
  BOM, and row ↔ marker linking. Mark facilities with no name as "unnamed" (بدون اسم) in muted text.
- **Statistics:** PCBS figures as cards or a table with value, unit, year, type badge
  (census / projection / governorate), and source link.
- **Chart:** the Recharts chart for the current view (population trend line, per-1,000 comparison
  bars, population-change bars). Arabic-aware axes and tooltips, locale number formatting,
  semantic colours, a title, a source note, and a "download PNG" button.
- **Comparison:** when two localities are compared, a side-by-side card layout with the
  difference highlighted.

### 6.5 Report page
Rebuild the report as a real React page using the same data the backend uses (add a JSON
endpoint such as `GET /api/report/data` if one does not exist; keep the existing HTML endpoint working).
- An A4-proportioned "paper" layout centred on a grey background, with a toolbar on top:
  language, download HTML, print / save as PDF.
- Content: title, locality, governorate, date. A sample-data banner when it applies. A row of stat
  cards (population and type, change %, counts and per-1,000 rates by type, health gap %). A live
  interactive map (non-draggable) with the gap and facilities. The population chart.
  Up to 3 preliminary recommendations, each tied to its figure. A facilities summary by type (counts),
  with the full list collapsed or on a second page. The "Data sources and limitations" box.
- **Print CSS:** `@page A4`, hide the toolbar and app chrome, avoid breaking cards across pages,
  keep the map and chart readable in print. The one-page summary must fit on page 1.
- Empty state when there is no report yet: explain how to make one, with a button.

### 6.6 Documents page
- Cards or a table of indexed documents: title, issuer, year, type badge, scope, page count, link.
- The indexing report: flagged scanned pages and skipped files, as warning badges.
- A search box that calls the existing search through the agent, or a direct endpoint if you add one,
  showing passages with title, page and article.
- An empty state explaining how to add PDFs (`docs_server/documents/` + `catalogue.csv`).

### 6.7 System states (all pages)
- Loading skeletons for meta, state and documents.
- Error boundaries per region (map, chat, results), so one failure does not blank the app.
- Toasts for transient events (area changed, report ready, CSV downloaded).
- A clear banner when the backend or database is unreachable (503), with a retry button.
- Rate-limit (429) and fallback-model notices shown in the chat as callouts.

---

## 7. RTL and internationalisation

- Put every user-facing string in `frontend/src/i18n.ts` (or split it into `locales/ar.ts` and
  `locales/en.ts`). No hard-coded strings in components.
- Set `dir` and `lang` on `<html>` when the language changes. Use logical CSS properties only.
- Mirror direction-dependent icons (arrows, chevrons, drawer handles) in RTL. Do not mirror the map,
  charts' time axes, or numbers.
- Charts: in Arabic, keep time axes reading left-to-right (2017 → 2026) but use Arabic labels.
- Test every page in both languages at 1440 px, 1280 px, 768 px and 390 px wide.

---

## 8. Accessibility and quality

- Keyboard navigation for everything (composer, chips, table, dialogs, layer control). Visible focus rings.
- ARIA labels on icon buttons, `aria-live="polite"` for new answers and status messages.
- Respect `prefers-reduced-motion`.
- Colour is never the only signal: facility types also differ by icon shape.
- Performance: lazy-load the report and documents pages, memoise heavy map layers, and keep the
  initial JS bundle reasonable (report the size after `vite build`).
- TypeScript strict mode, no `any` in new code, ESLint with the React hooks rules.

---

## 9. Structure (suggested)

```
frontend/src/
  app/            App shell, router (react-router or a simple state switch), providers
  api/            api client (keep X-Session-Id handling), TanStack Query hooks
  components/ui/  shadcn/ui primitives you actually use
  features/
    chat/         ChatPanel, MessageList, Message, Composer, Citations, ToolTimeline, ExampleQuestions
    map/          MapView, LayerControl, FacilityMarker, StudyAreaLayer, GapLayer, DrawControls
    study-area/   StudyAreaPanel
    results/      ResultsDrawer, FacilitiesTable, StatsPanel, ChartPanel, ComparisonPanel
    report/       ReportPage, ReportPaper, print.css
    documents/    DocumentsPage, PassageSheet
    system/       StatusIndicator, SampleBadge, ErrorStates, Toasts
  i18n/           ar.ts, en.ts, useT()
  lib/            formatters (numbers, distances, dunams), stripCitationMarkers, colours
  types.ts
```

---

## 10. Phases (stop and report after each)

| Phase | Deliverable | Done when |
|---|---|---|
| 1. Plan | Component tree, libraries, backend changes (if any), screenshots of the current UI | I approve the plan |
| 2. Foundation | Tailwind + shadcn/ui set up, fonts, design tokens, i18n structure, app shell with top bar, page switching, language toggle, status indicator, sample badge | Both languages render the shell correctly at all four widths |
| 3. Chat + study area | Chat panel, composer, example questions, message rendering with marker stripping, citations sheet, tool timeline, notices, follow-up chips, study-area panel | The demo questions work from the new chat |
| 4. Map + results | New map with custom markers, clustering, layer/legend control, basemaps, linking, results drawer with table, stats, chart, comparison | Map ↔ table linking works; CSV export opens correctly in Excel with Arabic |
| 5. Report + documents | React report page with print CSS, documents page, optional streaming of tool calls (only if simple; propose it first) | The Ramallah report prints on A4 with the summary on page 1 |
| 6. Polish + tests | Loading/empty/error states everywhere, accessibility pass, optional dark theme, Vitest tests for formatters, marker stripping, i18n and key components, one Playwright smoke test of the demo scenario | `npm run build` succeeds, tests pass, `docker compose up --build` serves the new UI |

---

## 11. Acceptance: the demo scenario must work end to end, in Arabic and English

1. Ask «أعطني تقريراً عن رام الله، وحدد المناطق التي تبعد أكثر من كيلومتر عن أقرب مركز صحي».
   See a short answer with key-figure chips, mapped health facilities, green served areas and red gaps,
   the facilities table, the 2026 projected population with source, and no raw `【…】` markers.
2. Type «غيّر المسافة إلى 800 متر» (or click the suggestion chip). The gap updates without asking for the place.
3. Type «قارن مع البيرة». Get the comparison panel and chart.
4. Ask «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟». Get an answer with citation chips; open the cited page.
5. Open the report. It looks professional on screen and prints on A4.
6. Stop the OSM server (set `"enabled": false` in `mcp_servers.json` and restart). The app shows a clear
   "OpenStreetMap source unavailable" message, and statistics questions still work.

---

## 12. Do not

- Do not change the agent, MCP servers, prompts or geometry logic, except small backward-compatible
  API additions you listed in the plan and I approved.
- Do not remove the sample-data warnings, the OSM attribution, the citations or the tool log.
- Do not add external services that need API keys, analytics or tracking.
- Do not load fonts, map libraries or icons from CDNs at runtime if an npm package exists
  (map tiles from OSM are fine).
- Do not hard-code text in components; all text goes through i18n.
- Do not write long, abstract code. Three students must be able to explain every component.


# PalGIS Assistant – User guide

For planners and anyone using the app. No GIS knowledge is needed.
To install and start the app, see [setup_guide.md](setup_guide.md) (one command: `docker compose up --build`).

## 1. First steps

1. Open <http://localhost:8000>.
2. Choose the language with the **English / العربية** button at the top. It changes the interface, the answers and
   the reports. You can also simply ask in either language: the answer follows the language of the question.
3. Type a question in the chat box («اكتب سؤالك هنا…» / "Type your question here…") and press **Send / إرسال**.

Try: «كم عدد المدارس في نابلس؟» or "Show the areas in Ramallah more than 1 km from the nearest health centre".

## 2. The screen

| Part | What it does |
|---|---|
| **Study area** panel (منطقة الدراسة) | Search and choose a locality, set the radius around a clicked point, choose facility types for the map |
| **Map** (الخريطة) | Shows the study area, facilities, coverage gaps (red), buildings, roads and routes. A legend explains the colours |
| **Chat** (المحادثة) | Your questions and the answers, with sources and the steps taken |
| **Table and chart** | The numbers behind the answer; **⬇️ Download the table (CSV)** |
| **Pages**: Assistant · Report · Documents | The locality report page and the list of indexed regulations |
| **System status** dot | Green = all services running. Click it to see each data source and the language model |

## 3. Choosing where to ask about

You can name the place in the question («في جنين»), or set the study area on the map first:

| Study area | How |
|---|---|
| A locality | Name it in the question, or search for it in the Study area panel |
| A point with a radius | Click the map, then set the radius (50–5,000 m). Useful for "nearest" questions |
| Your own area | Use the drawing tools (top-left of the map) to draw a polygon or rectangle |
| Route points | Click **🧭 Route between two points**, click A then B, then **Find the fastest route** |

About two thirds of localities have no outline in OpenStreetMap. For them the study area is a **2 km circle around
the locality centre**, marked "approximate".

## 4. What you can ask

| Topic | Examples |
|---|---|
| Facilities (schools, health, pharmacies, parks) | «ما هي الصيدليات في البيرة؟» · "How many schools are in Tubas?" |
| Nearest facility | (click a point) «ما أقرب مركز صحي إلى هذه النقطة؟» |
| Coverage gaps / where to build | «حدد المناطق في الخليل التي تبعد أكثر من كيلومتر عن أقرب مركز صحي» · «أين أفضل مكان لبناء مدرسة في جنين؟» · then «غيّر المسافة إلى 800 متر» |
| Population (PCBS) | "Population of Bethlehem in 2026" · «كيف تغيّر عدد سكان نابلس بين 2017 و2026؟» |
| Comparisons and rates | «قارن عدد الصيدليات لكل 1000 نسمة بين رام الله ونابلس» |
| Buildings and roads | «كم عدد المباني في البيرة؟» · «كم مبنى يقع ضمن 100 م من شارع الإرسال؟» |
| Fastest route | "Fastest route from Nablus to Ramallah" · «أقصر وقت من هذه النقطة إلى أقرب مستشفى» |
| Rules and regulations | «ما هي نسبة البناء المسموحة في منطقة سكن ب؟» · "What are the parking requirements for a shop?" |
| Report | «أعطني تقريراً عن قلقيلية» |

Follow-up questions work: the assistant remembers the last 4 questions and answers.
If a place name is ambiguous (two villages with the same name), the assistant asks which one you mean.

## 5. Reading an answer

- **The answer** gives the numbers with their units, year and source.
- **📚 Sources** (المصادر): for rules questions, the document title, page and article. Click to read the page.
- **How did we get this result?** (كيف حصلنا على هذه النتيجة؟): every step, its inputs, a short result, the time
  taken, and **Why?** (لماذا؟): the reason the step was needed.
- **⚡ Saved result** (نتيجة محفوظة): the same question, or one with the same meaning, was answered in the last 7 days,
  so the saved answer is shown at once. Click **Recompute** (إعادة الحساب) to work it out again with the latest data.
- **⏳ notice**: the main language model was busy, so a smaller backup model answered.

## 6. Reports

| Report | How to get it | Content |
|---|---|---|
| **Answer report** | The 📄 link under any answer: "Report of this answer (print or save)" | Question, AI-written summary and findings, map, table, chart, up to 3 recommendations, steps with reasons, sources, data notes |
| **Locality report** | Ask «أعطني تقريراً عن …», or click **📄 Report** in the Study area panel | Population trend, facility counts and rates, health coverage gap, map, chart, recommendations |

Use **🖨️ Print / save as PDF** on the report page. **✨ Rewrite with AI** writes a new text. Any number in the AI
text that does not come from the data is removed automatically.

## 7. Good to know (limits)

- **"Mapped facilities"**: facilities come from OpenStreetMap. If something is not found, it may exist but not be
  mapped. Data in Gaza may not reflect the current situation.
- **Population** figures are PCBS projections (2017–2026); Gaza figures are pre-war projections. Census 2017
  details are available for Ramallah & Al-Bireh only.
- **Distances** for gaps and "nearest" are straight-line distances.
- **"Best place to build"** answers show the areas farthest from existing facilities (the coverage gap). They do
  not consider land use, slope, land price, ownership or zoning: use them as a first screening only.
- **Routes** are estimates by car: no traffic, no checkpoints or closures, one-way streets not considered.
  Routes between Gaza and the West Bank are not possible (the road networks are not connected).
- **Not covered**: East Jerusalem (J1), land parcels, walking or public-transport routes, neighbourhoods.
- **Land use** from GeoMOLG master plans is not available yet.
- If you see «⚠️ تم تجاوز حدّ الاستخدام لدى Groq» ("Groq usage limit reached"), wait a minute and ask again.
  Saved answers still work.

## 8. Problems

| You see | Do this |
|---|---|
| "The PalGIS server cannot be reached" | The app is not running: start it with `docker compose up` |
| "The spatial database is not available" | Start the database: `docker compose up -d db` |
| A data source shows "Error" in System status | Other features still work; tell the team (`scripts.check_servers`) |
| The map is grey | Map tiles need an internet connection |
| A wrong or old answer marked ⚡ | Click **Recompute** |
| Start over | **🗑️ Clear the conversation** |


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
| GeoMOLG (optional) | master-plan land use at a point | terms not confirmed (not used) | – | public access unconfirmed; disabled while `GEOMOLG_LANDUSE_URL` is empty |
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


# PalGIS Assistant – Developer guide

For the team and anyone changing the code. Install first: [setup_guide.md](setup_guide.md).
How the parts fit together: [system_design.md](system_design.md). Exact names and values: [reference.md](reference.md).

## 1. Repository layout

```
agent/          the agent, our 10 analysis tools, saved results, tool log + reasons, MCP hub   (Student A)
geo/            PostGIS helpers, routing, Palestine outline, OSM downloads, database tables     (Student A)
arcgis_server/  MCP server: GeoMOLG land use (off)                                             (Student A)
pcbs_server/    MCP server: PCBS statistics + the CSV files                                     (Student B)
docs_server/    MCP server: PDF indexing and hybrid search + the PDFs                           (Student B)
backend/        FastAPI app, sessions, reports                                                 (Student C)
frontend/       React + TypeScript web app                                                     (Student C)
scripts/        start, data loading, checks, evaluation
db/             database image (PostGIS + pgRouting) and seed data
tests/          evaluation questions and results (unit tests live next to each package)
docs/           this documentation
```

**Web app** (`frontend/src/`)

| File | What it does |
|---|---|
| `app/` (`TopBar.tsx`, `useConversation.ts`, …) | Page layout, language switch, conversation state (asks, recompute, errors) |
| `api/index.ts` | All calls to the backend (`/api/...`) with the session id |
| `components/Chat.tsx` | Messages, sources, the steps table with "Why?", ⚡ saved result + Recompute |
| `components/MapView.tsx` | Leaflet map: layers, legend, click a point, drawing tools, route button |
| `components/Sidebar.tsx` | Study area panel: locality search, radius, facility types, Report and Clear buttons |
| `components/DataPanel.tsx` | Table, chart and CSV download |
| `components/ReportPage.tsx`, `DocumentsPage.tsx` | Report page (print, rewrite with AI) and the indexed documents list |
| `features/` | Study-area chip, status indicator, offline / sample / data notices, error boundary |
| `i18n/ar.ts`, `i18n/en.ts`, `names.ts` | Every interface text in both languages; Arabic / English names of data keys |
| `types.ts`, `index.css` | Shared types; colours and fonts |

## 2. Rules every change must keep

These come from the project brief (full list in `CLAUDE.md`).

1. **Simple code.** Short functions, comments, no clever abstractions: every file must be explainable in a demo.
2. **The model never computes numbers.** Distances, areas, rates and percentages come from tools / SQL only.
3. **Measure in EPSG:32636, display in EPSG:4326.** Keep geometry in SQL (PostGIS); no Shapely / GeoPandas.
4. **Never present sample data as real PCBS data.**
5. **Rules answers only from retrieved passages**, with title, page and article. Never invent them.
6. **OSM = "mapped facilities"**: "not found" does not mean "does not exist".
7. **Ask before adding layers or features**; keep out-of-scope items out (parcels, walking routes, accounts, …).
8. **No secrets in code.** `GROQ_API_KEY` only in `.env`.
9. **The app keeps running** if OSM, ArcGIS or Groq fails: a clear message in the user's language, never a crash.
10. **Two languages everywhere**: every UI text in `frontend/src/i18n/ar.ts` and `en.ts`; every fixed backend
    message in both languages; data sent to the app is language-neutral (keys + `name` / `name_en`).

Style: code, comments and docstrings in English; MCP tool docstrings in English with one Arabic example.
Frontend: Tailwind classes with logical sides (`ms-`, `pe-`, `start-`); colours and fonts only in `src/index.css`.

## 3. Everyday workflow

```bash
docker compose up -d --build                 # app + database
# ... change code (the project folder is mounted into the container; restart the app for Python changes)
docker compose restart app
docker compose run --rm app pytest           # must stay green
cd frontend && npm run build && npm run lint # after frontend changes (type check + lint)
docker compose run --rm app python -m scripts.run_eval   # after changing prompts or tools
```

Commit with your own name. Never commit `.env`, `cache/` or `frontend/dist/`.

## 4. Tests

- **Unit tests** (104): `pytest` from the project root. They are offline: a fake LLM, fake OSM data and
  `EMBED_MODEL=fake`. Tests that need geometry take the `postgis` fixture (`conftest.py`) and are skipped if the
  database is not running. `conftest.py` sets `SAVED_RESULTS=0`; cache tests switch it on themselves.
- **Evaluation**: `scripts/run_eval.py` asks the 45 questions in `tests/test_questions.csv` with the real model
  and writes `tests/results.csv` (tools called, answer, time, whether the expected tool was used).
  Target: expected tool used in ≥ 85% (39/45); current 42/45. It empties the answer cache first so every question is
  really worked out (except the `cache` category, which tests saved answers). One run uses a large part of the Groq
  free daily quota: run it once, not in parallel with other work.
- **Numbers**: fill `qgis_expected` in `tests/test_questions.csv` from QGIS (same area, measured in EPSG:32636) and
  compare with `results.csv`.

## 5. How to …

### Add an analysis tool
1. Write the geometry as SQL in `geo/helpers.py` (or `geo/routing.py`), returning GeoJSON dicts and plain numbers.
2. Add an `@tool` function in `agent/tools.py` → `build_local_tools`. Short docstring in English + one Arabic example.
   Log each step with `log(...)`; put map layers / table / chart in `S.view`; return a short JSON summary.
3. Add the step name to `agent/tool_reasons.py` (step name and reason in both languages). `test_reasons.py` fails
   until every logged step has one.
4. If it is slow, wrap the heavy call with `step_cache.run(...)`.
5. Bump `CACHE_VERSION` in `agent/answer_cache.py` if it changes existing answers.
6. Add a unit test (offline) and an evaluation question; run `pytest` and `scripts.run_eval`.

### Add a regulation document
1. Put the PDF in `docs_server/documents/` and add one row to `catalogue.csv` (only catalogued PDFs are indexed).
2. Restart the app (the index is rebuilt when PDFs or the catalogue change) or run `python -m docs_server.build_index`.
3. Check `docs_server/index_report.csv` for scanned pages (no OCR) and fixed reversed-Arabic lines.
4. Run `python -m scripts.calibrate_docs` and set `DOCS_MIN_SIMILARITY` in `.env` if it suggests a new value.
5. If you change the indexing code, bump `build_index.INDEX_VERSION`.

`python -m scripts.download_documents` re-downloads the 5 MoLG regulations (list at the top of the script).

### Update PCBS data / add missing localities
- Run `python -m scripts.prepare_localities` to rebuild `localities.csv`, `population.csv`, `governorates.csv`,
  `enrolment.csv` and the region outlines from the PCBS pages.
- Localities it could not place are in `localities_review.csv`: type their lat / lon there and run it again.
  Never invent coordinates.
- A new PCBS Excel table: save it in `pcbs_server/raw/`, edit the SETTINGS block of `pcbs_server/prepare_data.py`
  (file, sheet, columns) and run `python -m pcbs_server.prepare_data`.
- Changing the CSV files changes the data version, so saved answers are not reused.

### Refresh OpenStreetMap data
- `python -m scripts.load_osm` downloads the Geofabrik extract (~120 MB, kept in `cache/geofabrik/`), saves
  facilities and roads for all of Palestine, buildings for Ramallah & Al-Bireh, builds the routing network and clears
  saved answers. Options: `--buildings <governorate>` (buildings for another governorate before a demo), `--force`
  (download again), `--boundaries` (fetch locality outlines from Nominatim), `--outlines` (take outlines from the extract).
- To start from nothing: `python -m geo.db --clear-cache`.

### Make a new database seed
With the database running, from the project folder:
```bash
docker compose exec -T db pg_dump -U palgis -d palgis --no-owner --no-privileges -t boundaries -t osm_fetch \
  -t facilities -t feature_fetch -t buildings -t roads | gzip -9 > db/seed/20_palgis_osm_cache.sql.gz
```
Keep each file under 50 MB (GitHub refuses files over 100 MB): split into `21_…`, `22_…` if needed.
Test it on an empty database before committing.

### Change the system prompt
Edit `agent/prompts.py` (rules are numbered). The prompt is part of the data version, so saved answers are
invalidated automatically. Run the evaluation afterwards.

### Add an interface text
Add the key to both `frontend/src/i18n/ar.ts` and `en.ts` (the build fails if they differ).

### Update the diagrams
Edit the Mermaid text in `docs/diagrams/*.md`, then export the images with
[mermaid-cli](https://github.com/mermaid-js/mermaid-cli) and the settings in `docs/diagrams/mermaid.json`
(natural size, wider labels). `mmdc` reads Markdown directly and writes one image per diagram:
```bash
npm install @mermaid-js/mermaid-cli           # in any folder outside the project
# optional: use your installed Chrome instead of downloading one
#   PUPPETEER_SKIP_DOWNLOAD=1 before install, and a puppeteer.json with {"executablePath": "<path to chrome>"} (-p puppeteer.json)
npx mmdc -i docs/diagrams/architecture.md -o docs/diagrams/img/architecture.png -c docs/diagrams/mermaid.json -s 2 -b white
```
Rename the outputs (`architecture-1.png`, …) to the names the pages use (`architecture_context.png`, …).
Keep Arabic out of the diagram labels: the image renderer draws mixed Arabic / English in the wrong order.

## 6. Troubleshooting (development)

| Problem | Cause / fix |
|---|---|
| Tests skipped "PostGIS not running" | `docker compose up -d db` |
| Answers come back instantly with ⚡ while testing a change | Saved answers: use Recompute, `SAVED_RESULTS=0`, or `python -m geo.db --clear-cache` |
| "Groq usage limit" all the time | The free daily token quota is used up (200,000 tokens per model); wait, or test with saved answers |
| A route says "network being prepared" | The routing network is built in the background after start (~20 s) |
| An MCP server shows "Error" | `python -m scripts.check_servers`; switch one off with `DISABLE_SERVERS` |
| Old data after pulling a new seed | The seed loads only into an empty volume: run `scripts.load_osm`, or `docker compose down -v` (**deletes the local database**) |

More start-up problems: [setup_guide.md](setup_guide.md#a-with-docker-recommended).


# OSM MCP server: tools and how PalGIS uses them

Server: `jagan-shanmugam/open-streetmap-mcp`, PyPI `osm-mcp-server` **0.1.1**, started as
`osm-mcp-server` (stdio). Tools were listed on first connection (`scripts/check_servers.py` prints them):

| Tool | Arguments | Used by PalGIS? |
|---|---|---|
| `geocode_address` | address | **Yes – place names in route questions** (`fastest_route`; only results inside Palestine are kept; Nominatim limited to Palestine is the fallback). Not for locality boundaries (they need `polygon_geojson=1`, which this tool does not request) |
| `reverse_geocode` | latitude, longitude | No |
| `find_nearby_places` | latitude, longitude, radius, categories, limit | No – nodes only, and it truncates to `limit` before filtering |
| `search_category` | category, min/max latitude/longitude, subcategories | **Yes – all facility lookups** |
| `find_schools_nearby` | latitude, longitude, radius, education_levels | No – also returns kindergartens/universities |
| `get_route_directions` | – | No – routes are computed in our own PostGIS with pgRouting (`geo/routing.py`), on the saved roads, so they work offline and the numbers come from SQL |
| `suggest_meeting_point`, `explore_area`, `analyze_commute`, `find_ev_charging_stations`, `analyze_neighborhood`, `find_parking_facilities` | – | No (out of scope) |

## Mapping our needs to real tools

| Our need | Call |
|---|---|
| Schools | `search_category(category="amenity", subcategories=["school"], bbox)` |
| Health facilities | `search_category("amenity", ["hospital","clinic","doctors"])` + `search_category("healthcare", ["centre"])` |
| Pharmacies | `search_category("amenity", ["pharmacy"])` |
| Parks and playgrounds | `search_category("leisure", ["park","playground"])` |
| Locality polygon | Nominatim directly in `geo/helpers.get_locality_boundary`, then named areas from the Geofabrik extract (`scripts.load_osm --outlines`); saved in `boundaries` |

All four categories are available. **Gap found:** `search_category` asks Overpass for nodes, ways and
relations with `out body`, which returns no coordinates for ways/relations, so it **drops every
facility mapped as an area** (common for schools and parks). We therefore use the allowed fallback
`geo/osm_fallback.py` for ways/relations (`out center bb`), merge with the server's points and
de-duplicate (same name within 100 m, or a point inside an area of the same type).

**Second gap (found 2026-12-04):** overpass-api.de now answers **406 Not Acceptable** to requests
without a User-Agent. osm-mcp-server 0.1.1 sends none and has the overpass-api.de address hard-coded,
so its `search_category` fails every time. Following the ERD's mitigation ("call Overpass from a small
helper"), `agent/osm_data.py` still asks the MCP server first, and when that call fails it takes the
points from `geo/osm_fallback.py` too. The helper sends our own User-Agent and tries several public
Overpass servers in turn (`OVERPASS_URLS` in `.env`; default: overpass-api.de, overpass.private.coffee,
maps.mail.ru), starting with the last one that worked, because the main server is often overloaded
(502 / timeouts). The tool log shows the source of each result («OSM MCP server + Overpass areas»,
«Overpass helper (the OSM MCP server failed)» or «PostGIS cache»). When OSM is switched **off**
(`"enabled": false` or `DISABLE_SERVERS=osm`), there is no fallback: the app says OSM is unavailable
(test question 20).

## Why the model does not call OSM tools directly

The raw OSM results include every OSM tag and can be thousands of tokens, which breaks Groq's
per-minute token limits and would tempt the model to count or measure itself. The agent's
analysis tools (`find_facilities`, `nearest_facilities`, `coverage_gap`, `facility_rates`,
`locality_report` in `agent/tools.py`) call `search_category` through the MCP client, cache the
results in PostGIS (tables `osm_fetch` + `facilities`), do all maths in PostGIS through `geo/helpers.py`,
and return a short summary to the model.
Every call still appears in the tool log.

## Usage policy

Nominatim: own User-Agent, ≤ 1 request/second, results cached (PostGIS table `boundaries`).
Overpass: own User-Agent, results saved in PostGIS (tables `osm_fetch` + `facilities`) and reused for 7 days for
any area inside a saved download; older saved data are used when OpenStreetMap cannot be reached.
`python -m scripts.load_osm` saves facilities and roads for all of Palestine from the Geofabrik extract (run it before a demo). Attribution
"© OpenStreetMap contributors" is always shown on the map and in the report.


# PalGIS Assistant – Reference

Exact facts to look up: tools, API, database, settings, commands and defaults.
For explanations, see the [system design](system_design.md).

Contents: [Tools](#1-tools-the-model-can-call) · [MCP servers](#2-mcp-servers) · [HTTP API](#3-http-api) ·
[Database](#4-database-tables) · [Data files](#5-data-files) · [Settings](#6-settings-env) ·
[Commands](#7-commands) · [Defaults](#8-defaults-and-fixed-values)

---

## 1. Tools the model can call

18 tools in total: 10 written by us, 6 PCBS tools and 2 ArcGIS tools. The ArcGIS tools are offered only when that
server starts. Every tool also takes an optional `reason` (one sentence: why this step is needed).

**Analysis tools** (`agent/tools.py`)

| Tool | Inputs | What it does |
|---|---|---|
| `set_study_area` | `locality_name` | Sets the study area to a locality (OSM outline, or an approximate 2 km circle) |
| `find_facilities` | `facility_type`, `radius_m?` | Lists and counts mapped facilities in the study area, draws them |
| `nearest_facilities` | `facility_type`, `n=3` | The n nearest facilities to the clicked point (or the locality centre), straight-line metres |
| `coverage_gap` | `facility_type?`, `distance_m?` | Parts of the area farther than the distance from every facility: dunams and %, drawn in red |
| `built_up` | `include` = both / buildings / roads | Building count and footprint (dunams, %), road length per class (km) |
| `buildings_near_road` | `distance_m=100`, `road_name?` | Buildings within a distance of a named road (or the route / nearest road) |
| `fastest_route` | `to_place?`, `from_place?`, `to_facility_type?` | Fastest driving route on mapped roads: km, estimated minutes, street list |
| `facility_rates` | `localities[]`, `facility_types?` | Facility counts and facilities per 1,000 residents; compares localities |
| `locality_report` | `locality_name?` | Builds the one-page locality report |
| `search_documents` | `query`, `municipality?`, `doc_type?` | Searches the regulations (calls the docs MCP server); returns cited passages |

`facility_type` is one of `schools`, `health`, `pharmacies`, `parks` (OSM tags in `geo/osm_fallback.py`).

**PCBS tools** (`pcbs_server/server.py`). Each returns `{status: "ok", value, unit, year, data_type, geography,
source_title, source_url}` or `{status: "not_available", reason, suggestion}`.

| Tool | What it does |
|---|---|
| `list_layers` | The layer catalogue (what data exists, coverage, source) |
| `find_locality` | Finds a locality by Arabic or English name; returns several if ambiguous |
| `get_population` | Population of a locality for a year 2017–2026 |
| `population_change` | Change between two years for one or more localities |
| `get_census_indicator` | 2017 census figure (governorate level): `pop_total`, `age_5_9`, `age_10_14`, `age_5_14_share` |
| `get_enrolment` | Basic-stage students per governorate and school year |

**ArcGIS tools** (`arcgis_server/server.py`, off while `GEOMOLG_LANDUSE_URL` is empty): `describe_landuse_layer`,
`landuse_at_point(lat, lon)`.

---

## 2. MCP servers

Configured in `mcp_servers.json`, started once by `agent/mcp_hub.py` (stdio). A server that fails to start, or does
not answer within 20 s, is marked unavailable. To switch a server off, set `"enabled": false` in `mcp_servers.json`
(e.g. to demo the "OSM unavailable" case) or use `DISABLE_SERVERS=osm,arcgis`.

| Server | Code | Tools | Given to the model |
|---|---|---|---|
| `osm` | PyPI `osm-mcp-server` 0.1.1 (not ours, see [osm_tools.md](osm_tools.md)) | `search_category` and others | No – used inside our tools |
| `pcbs` | `pcbs_server/` | 6 (above) | Yes, all |
| `docs` | `docs_server/` | `list_documents`, `search_documents`, `get_passage` | Through our `search_documents` wrapper |
| `arcgis` | `arcgis_server/` | 2 (above) | Yes, when running |

---

## 3. HTTP API

Base URL `http://localhost:8000`. Interactive documentation: `/docs`. Calls about a conversation (marked ●) need
the header `X-Session-Id: <uuid>`; the web app creates one per browser. `health`, `status`, `meta`, `documents` and
`passage` do not.

| Method | Path | Body / query | Purpose |
|---|---|---|---|
| GET | `/api/health` | – | `ok` (Docker health check) |
| GET | `/api/status` | – | Status of each MCP server, PostGIS and the Groq models |
| GET | `/api/meta` | – | Localities, facility types, server status, models |
| GET | `/api/state` ● | – | Current conversation: study area, map layers, table, chart, messages |
| POST | `/api/ask` ● | `{question, language, refresh}` | Ask a question; `refresh: true` = recompute instead of using a saved answer |
| POST | `/api/area/locality` ● | `{pcbs_code}` | Study area = a locality |
| POST | `/api/area/point` ● | `{lat, lon, radius_m?}` (50–5,000 m) | Study area = a clicked point with a radius |
| POST | `/api/area/polygon` ● | `{geometry}` | Study area = a polygon drawn on the map |
| POST | `/api/area/radius` ● | `{radius_m}` | Change the radius around the clicked point |
| POST | `/api/route/points` ● | `{start: [lat, lon], end: [lat, lon]}` | Remember route points A and B (`null` removes one) |
| POST | `/api/clear` ● | – | Clear the conversation: study area, messages, answer reports |
| POST | `/api/report` ● | `{language}` | Build the one-page report for the current locality |
| GET | `/api/report` ● | `lang` | Locality report page (HTML) |
| GET | `/api/report/answer/{id}` ● | `lang`, `ai=true`, `refresh=false` | Report of one answer (HTML); `ai=false` = data only, `refresh=true` = rewrite the text |
| GET | `/api/documents` | – | Indexed documents and the indexing report |
| GET | `/api/passage` | `doc_id`, `page` | Full text of one page (for citations) |

The exact request bodies are in `/docs` (generated from `backend/main.py`).

---

## 4. Database tables

PostgreSQL 17 + PostGIS 3.6 + pgRouting, database `palgis` (`geo/db.py` creates the tables). Open them in QGIS at
`localhost:5433`, user / password `palgis`.

| Table | Content | Rows now |
|---|---|---|
| `regions` | West Bank and Gaza outlines (`PS-WB`, `PS-GZ`) and 16 governorates | 18 |
| `boundaries` | Locality outlines (OSM) or approximate 2 km circles (`approximate = true`) | 459 (149 outlines) |
| `osm_fetch`, `facilities`, view `facilities_latest` | Facility downloads and points | schools 1,978 · health 801 · pharmacies 986 · parks 2,622 |
| `feature_fetch`, `roads`, `buildings` | Road and building downloads | 78,074 roads · 27,265 buildings (Ramallah & Al-Bireh) |
| `road_edges`, `road_nodes` | Routing network: roads cut at junctions, with length and time cost | 842,632 edges |
| `answer_cache` | Saved answers (key, data version, meaning, result, session changes, hits) | – |
| `step_cache` | Saved heavy steps | – |

The seed (`db/seed/*.sql.gz`) holds `boundaries`, `osm_fetch`, `facilities`, `feature_fetch`, `buildings` and `roads`. `regions` is loaded from `geo/data/palestine_regions.geojson` and the routing network is built by the app on start; the two cache tables start empty.

---

## 5. Data files

| File | Content |
|---|---|
| `pcbs_server/data/localities.csv` | 463 localities: PCBS code, Arabic / English name, other spellings, governorate, type, lat / lon |
| `pcbs_server/data/population.csv` | Population per locality, 2017–2026 (PCBS projections) |
| `pcbs_server/data/governorates.csv` | The 16 governorates |
| `pcbs_server/data/census_2017.csv` | Census 2017 indicators (Ramallah & Al-Bireh governorate) |
| `pcbs_server/data/enrolment.csv` | Basic-stage students per governorate |
| `pcbs_server/data/layer_catalogue.csv` | What each data layer is, its coverage and source |
| `pcbs_server/data/localities_review.csv` | 68 localities that could not be placed automatically (fill lat / lon to add them) |
| `geo/data/palestine_regions.geojson` | Governorate and region outlines |
| `docs_server/documents/catalogue.csv` + PDFs | The 6 indexed documents (5 MoLG regulations + Ramallah permit leaflet) |
| `tests/test_questions.csv`, `tests/results.csv` | The 45 evaluation questions and the latest results |

Where each dataset comes from, and its licence: [data_sources.md](data_sources.md).

---

## 6. Settings (`.env`)

Copy `.env.example` to `.env`. Only `GROQ_API_KEY` is required.

| Variable | Default | Meaning |
|---|---|---|
| `GROQ_API_KEY` | – | Groq key (keep it out of git) |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Main model (Groq retires models: `scripts.check_servers` tells you if one is gone) |
| `GROQ_FALLBACK_MODEL` | `openai/gpt-oss-20b` | Used once when the main model is rate-limited |
| `GROQ_CACHE_MODEL` | `openai/gpt-oss-20b` | Turns a question into its "meaning" for saved answers |
| `GROQ_REPORT_MODEL` | `qwen/qwen3.8-27b` | Writes answer reports and reads the map image, so it must accept images (`gpt-oss` cannot). If it fails, `GROQ_MODEL` writes the text without the image; then data only |
| `EMBED_MODEL` | `intfloat/multilingual-e5-base` | Embedding model for document search (`fake` in tests) |
| `DOCS_MIN_SIMILARITY` | `0.80` | Minimum similarity for a passage to count (calibrate with `scripts.calibrate_docs`) |
| `DATABASE_URL` | Docker sets it | `postgresql://palgis:palgis@localhost:5433/palgis` when running without Docker |
| `OVERPASS_URLS` | 3 public servers | Overpass servers for on-demand downloads, tried in order |
| `GEOFABRIK_URL` | Geofabrik "Israel and Palestine" extract | Source of the bulk OSM load |
| `SAVED_RESULTS` | `1` | `0` turns the answer and step caches off |
| `DISABLE_SERVERS` | empty | Comma-separated MCP servers to switch off |
| `GEOMOLG_LANDUSE_URL` | empty (in `mcp_servers.json` → `arcgis.env`) | ArcGIS land-use layer URL (`https://…/arcgis/rest/services/…/MapServer/0`); empty = off |
| `DOCS_INDEX_DIR`, `FRONTEND_DIST` | project folders | Where the search index and the built web app are |

---

## 7. Commands

Run from the project folder. With Docker, prefix Python commands with `docker compose run --rm app`.

| Task | Command |
|---|---|
| Start everything | `docker compose up --build` → <http://localhost:8000> |
| Stop | `Ctrl+C` or `docker compose down` (never `down -v` unless you want to delete the database) |
| Unit tests (offline) | `pytest` |
| Check servers, PostGIS and Groq models | `python -m scripts.check_servers` |
| Evaluation (45 questions → `tests/results.csv`) | `python -m scripts.run_eval` (`--only N1 N2`, `--model …`) |
| Ask from the command line | `python -m agent.cli "كم عدد الصيدليات في البيرة؟"` |
| Database status / clear saved OSM data and results | `python -m geo.db` / `python -m geo.db --clear-cache` |
| Load OSM facilities, roads, routing network (Geofabrik) | `python -m scripts.load_osm` (`--force`, `--buildings <governorate>`, `--boundaries`, `--outlines`) |
| Rebuild the PCBS locality files | `python -m scripts.prepare_localities` |
| Convert PCBS Excel to CSV | `python -m pcbs_server.prepare_data` |
| Download the MoLG PDFs and index them | `python -m scripts.download_documents` (`--force`, `--no-index`) |
| Rebuild the document index | `python -m docs_server.build_index` |
| Pick `DOCS_MIN_SIMILARITY` | `python -m scripts.calibrate_docs` |
| Web app development server | `cd frontend && npm run dev` → <http://localhost:5173> |
| Type check + build / lint the web app | `npm run build` / `npm run lint` |

---

## 8. Defaults and fixed values

| Item | Value |
|---|---|
| Coverage-gap distance | health 1,000 m · schools, pharmacies, parks 500 m (straight line) |
| Population year | 2026 (latest PCBS projection) |
| Fallback locality boundary | 2 km circle around the PCBS centre, labelled approximate |
| Measurement CRS / display CRS | EPSG:32636 / EPSG:4326 · 1 dunam = 1,000 m² |
| Model settings | temperature 0, max 6 tool calls per question, last 4 turns of history |
| MCP call timeout | 20 s |
| Saved results and OSM downloads | kept 7 days |
| Sessions | in memory, forgotten after 12 hours unused |
| Route speeds (km/h) | motorway 90 · trunk 70 · primary 55 · secondary 45 · tertiary 35 · unclassified 30 · residential 25 · service 15 · living street 10 · other 25 |


# Setup guide

## A. With Docker (recommended)

1. Install Docker Desktop (Windows/Mac) or Docker Engine + compose plugin (Linux).
   On Windows, Docker Desktop must be running (whale icon in the tray).
2. In the project folder: copy `.env.example` to `.env` and put your Groq key in it.
3. `docker compose up --build` → open <http://localhost:8000> (API documentation at `/docs`).
   This starts the PostGIS database (`db`) and the app (`app`); the app waits until the database is ready.
4. Optional, once: download and index the regulation PDFs:
   `docker compose run --rm app python -m scripts.download_documents`

Troubleshooting

| Symptom | Fix |
|---|---|
| `port is already allocated` | another app uses 8000: change `"8000:8000"` to `"8080:8000"` in `docker-compose.yml` and open :8080. If it is the database port 5433, change `"127.0.0.1:5433:5432"` to another free host port (and `DATABASE_URL` in `.env` if you run without Docker) |
| "PostGIS is not reachable" / «قاعدة البيانات المكانية غير متاحة» | the `db` container is not running: `docker compose up -d db`, then check with `docker compose run --rm app python -m geo.db` |
| Answer says GROQ_API_KEY is missing | create `.env` (not `.env.example`) and restart: `docker compose up` |
| "Groq rate limit" message | Groq's free tier allows about 8,000 tokens per minute and 200,000 tokens per day per model. The app retries 3 times, then switches once to the fallback model. A per-minute limit clears in a minute; a used-up daily quota resets the next day (saved ⚡ answers still work) |
| Map is grey | the browser needs internet for map tiles and the Leaflet library |
| `osm: error` in "حالة الخوادم" | the OSM server could not start; other features still work. Run `scripts.check_servers` |
| Building questions outside Ramallah & Al-Bireh are slow the first time | buildings there are downloaded on demand from public Overpass and then saved for 7 days. Preload a governorate with `scripts.load_osm --buildings <governorate>` and ask the demo questions once before the demo |
| Ran an older version before: no data outside Ramallah, or no routes | the seed is loaded only into an EMPTY database volume, so your old one was kept. Either `docker compose run --rm app python -m scripts.load_osm` (downloads the OSM extract, a few minutes), or `docker compose down -v` then `docker compose up --build` (**deletes your local database**, which only holds downloaded map data and saved answers) |
| Need to reset cached OSM data | `docker compose run --rm app python -m geo.db --clear-cache` (or delete everything, database included: `docker compose down -v`) |

## B. Without Docker (Windows or Linux)

Requires **Python 3.13** (the OSM MCP server needs ≥ 3.13), **Node.js 22+** (to build the React app)
and the PostGIS database. The easiest way is
to run only the database in Docker: `docker compose up -d db` (it listens on `localhost:5433`).
`DATABASE_URL` in `.env` already points there.

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate        Linux/Mac:  source .venv/bin/activate
pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
copy .env.example .env     # Linux: cp .env.example .env   – then add your key
cd frontend && npm install && npm run build && cd ..   # builds frontend/dist, served by the backend
python scripts/start.py    # backend + app on http://localhost:8000
```
While changing the interface, use `cd frontend && npm run dev` instead (http://localhost:5173, live reload).

Run tests with `pytest`. Run every other script with `python -m scripts.<name>` from the project folder.

## C. Looking at the data in QGIS

*Layer → Add Layer → Add PostGIS Layers → New*: host `localhost`, port `5433`, database `palgis`,
user `palgis`, password `palgis`. Add `boundaries` (locality polygons), `facilities_latest`
(mapped facilities), `buildings`, `roads` and `road_edges` (the routing network). Use QGIS's *Measure line* tool to
check distances from the app (ERD N3); measure areas in EPSG:32636 (set the project CRS to WGS 84 / UTM zone 36N).

## D. Testing a custom MCP server with MCP Inspector

```bash
npx @modelcontextprotocol/inspector python -m pcbs_server.server
npx @modelcontextprotocol/inspector python -m docs_server.server
```
(Run from the project folder, with the virtual environment active. Needs Node.js.)

## E. Demo checklist

1. No yellow SAMPLE banner (all PCBS rows are official).
2. `scripts.check_servers` passes.
3. The seeded database already has the OSM data. For buildings in another governorate run
   `docker compose run --rm app python -m scripts.load_osm --buildings <governorate>`. Then ask the demo questions
   once before presenting (`demo_questions.txt`): they are saved and come back instantly (⚡).
4. Demo (build prompt §14): report on Ramallah with 1 km health gap → «غيّر المسافة إلى 800 متر» →
   «قارن مع البيرة» → «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟» → open the cited page → «📄 التقرير».


# PalGIS Assistant – System design

This document explains **how the system is built and why**. It follows a shortened
[arc42](https://arc42.org/overview) template; the diagrams use the [C4 model](https://c4model.com/).
Editable diagram sources: [`diagrams/architecture.md`](diagrams/architecture.md), [`diagrams/sequence.md`](diagrams/sequence.md).

Contents: [1 Goals](#1-introduction-and-goals) · [2 Constraints](#2-constraints) · [3 Context](#3-context-and-scope) ·
[4 Solution strategy](#4-solution-strategy) · [5 Building blocks](#5-building-blocks) · [6 Runtime](#6-runtime-view) ·
[7 Deployment](#7-deployment-view) · [8 Cross-cutting concepts](#8-cross-cutting-concepts) ·
[9 Decisions](#9-architecture-decisions) · [10 Quality and evaluation](#10-quality-and-evaluation) ·
[11 Risks and limitations](#11-risks-limitations-and-technical-debt) · [12 Glossary](#12-glossary)

---

## 1. Introduction and goals

**What it is.** A bilingual (Arabic / English) AI assistant that answers spatial planning questions about
Palestinian localities. The user asks in plain language («كم عدد المدارس في نابلس؟», "Which parts of Jenin are more
than 1 km from a health centre?"), and gets a short answer, an interactive map, a table or chart, the sources, every
step taken with the reason for it, and a printable one-page report.

**Who it is for.** Municipal planners and decision makers without GIS skills.

**Coverage.** The West Bank and the Gaza Strip: 463 PCBS localities in 16 governorates (East Jerusalem J1 is not
included; see [§11](#11-risks-limitations-and-technical-debt)).

**Main capabilities**

| Capability | Example question |
|---|---|
| Facilities in an area (schools, health, pharmacies, parks) | «كم عدد الصيدليات في جنين؟» |
| Nearest facilities to a point | "Nearest pharmacy to this point" (after clicking the map) |
| Coverage gap (areas too far from a facility) | «حدد المناطق في رام الله التي تبعد أكثر من 1 كم عن أقرب مركز صحي» |
| Population, change, census, enrolment (PCBS) | "How did the population of Hebron change from 2017 to 2026?" |
| Facilities per 1,000 residents, comparisons | «قارن عدد المدارس لكل 1000 نسمة بين نابلس وجنين» |
| Buildings and roads (counts, footprint, lengths) | «كم مبنى يقع ضمن 100 م من شارع الإرسال؟» |
| Fastest driving route | "Fastest route from Nablus to Ramallah" |
| Rules and regulations (cited from official PDFs) | «ما هي الارتدادات المطلوبة في منطقة سكن أ؟» |
| One-page locality report and per-answer report | «أعطني تقريراً عن بيت لحم» |

**Quality goals (top 3)**

1. **Trustworthy numbers.** Every figure comes from code or a source, never from the language model, and is traceable.
2. **Understandable.** Every answer shows its steps and why each one was needed; the code is readable by beginners.
3. **Robust.** If OpenStreetMap, GeoMOLG or Groq fails, the app explains it clearly in the user's language and keeps working.

---

## 2. Constraints

| Constraint | Consequence |
|---|---|
| University project: 3 students, little GIS experience, 2-week deadline | Simple code, short functions, no clever abstractions |
| Free / open services only | Groq free tier (rate limits), OpenStreetMap, PCBS public tables |
| Groq free tier: ~8,000 tokens/min and 200,000 tokens/day per model | Saved results, a fallback model, short tool summaries |
| Must run on a student laptop with one command | Docker Compose, two containers, database seeded on first start |
| Arabic is the main language | RTL interface, Arabic document search, bilingual messages everywhere |
| Out of scope | Parcels, walking / transit routing, live traffic, checkpoints, neighbourhoods, user accounts, data editing |

---

## 3. Context and scope

![System context](diagrams/img/architecture_context.png)

| Neighbour | What is exchanged | When |
|---|---|---|
| User (browser) | Questions, map selections → answers, maps, tables, reports | Every request |
| Groq API | Prompts and tool schemas → tool calls and answer text; map image → report text | Every new question / report |
| OpenStreetMap | Facilities, roads, buildings, outlines, place names | Bulk load from the Geofabrik extract; on-demand Overpass / Nominatim |
| PCBS | Population projections 2017–2026, census 2017, enrolment | Downloaded once into CSV files |
| Ministry of Local Government | Building regulations (PDF) | Downloaded once and indexed |
| GeoMOLG ArcGIS | Master-plan land use at a point | Optional; switched off (no public URL) |

---

## 4. Solution strategy

| Problem | Approach |
|---|---|
| Understand free-form Arabic / English questions | An LLM **agent** (LangChain `create_agent` + Groq `gpt-oss-120b`) chooses among 18 tools |
| Correct numbers | The model never computes: tools run tested SQL in **PostGIS**, measured in EPSG:32636 (metres) |
| Connect different data sources the same way | **MCP servers** for PCBS, documents, OSM and ArcGIS, started once and kept open |
| Answer rules questions without inventing | **Hybrid RAG** (vectors + BM25) over the official PDFs; answers cite title, page and article |
| Driving routes | **pgRouting** on the OSM road network (Dijkstra, time cost from speed per road class) |
| Slow / limited LLM and APIs | **Saved results** (answer cache by meaning + step cache), data saved in PostGIS, fallback model |
| Explainability | A **tool log** with a reason for every step, shown in the chat and the report |

---

## 5. Building blocks

![Containers](diagrams/img/architecture_containers.png)

| Block | Folder / file | Responsibility | Owner |
|---|---|---|---|
| Web app | `frontend/` | React + TypeScript SPA: chat, Leaflet map and drawing, tables, charts, report and documents pages, AR/EN | Student C |
| Backend API | `backend/main.py`, `backend/sessions.py` | FastAPI endpoints, per-user sessions, answer snapshots | Student C |
| Reports | `backend/report.py`, `backend/answer_report.py`, `backend/ai_report.py` | Locality report, per-answer report, AI-written report text with number check | Student C |
| Agent | `agent/agent.py`, `agent/prompts.py` | Runs the model with the tools, fallback model, error messages | Student A |
| Analysis tools | `agent/tools.py` | The 10 tools we wrote (study area, facilities, gap, route, …) | Student A |
| Saved results | `agent/answer_cache.py`, `agent/step_cache.py` | Answer cache by meaning, cache of heavy SQL steps | Student A |
| Tool log and reasons | `agent/tool_log.py`, `agent/tool_reasons.py` | Logs each step with its reason, in both languages | Student A |
| MCP hub | `agent/mcp_hub.py`, `mcp_servers.json` | Starts the 4 MCP servers once and keeps their sessions open | Student A |
| OSM data access | `agent/osm_data.py`, `agent/built_data.py` | Facilities, buildings and roads, saved in PostGIS | Student A |
| Spatial library | `geo/helpers.py`, `geo/routing.py`, `geo/palestine.py`, `geo/db.py` | Spatial SQL, routing, Palestine outline, tables | Student A |
| OSM downloads | `geo/osm_extract.py`, `geo/osm_fallback.py`, `scripts/load_osm.py` | Geofabrik extract (bulk), Overpass (on demand) | Student A |
| PCBS server | `pcbs_server/` | 6 MCP tools over the PCBS CSV files | Student B |
| Documents server | `docs_server/` | PDF indexing and hybrid search (3 MCP tools) | Student B |
| ArcGIS server | `arcgis_server/` | 2 MCP tools for GeoMOLG land use (off) | Student A |
| Database | `db/` | PostgreSQL 17 + PostGIS 3.6 + pgRouting image and seed data | Student A |

The full list of tools, endpoints and tables is in the [reference](reference.md).

---

## 6. Runtime view

### 6.1 Asking a question (`POST /api/ask`)

![Asking a question](diagrams/img/sequence_ask.png)

1. The web app sends the question, the interface language and the session id.
2. A small model call turns the question into a fixed "meaning" (task, places, facility types, numbers). Code turns
   places into PCBS codes and builds a key. If the same key was answered in the last 7 days, the saved answer is
   returned at once (no tools, no big model), marked ⚡ with a «إعادة الحساب» (Recompute) button.
3. Otherwise the main model receives the system prompt, the last 4 turns, the question and the tool schemas.
   It calls tools (at most 6), each with a short reason. PCBS tools go straight to the PCBS MCP server; the analysis
   tools run spatial SQL in PostGIS and download OSM data only when it is not saved yet.
4. Tools return short JSON summaries to the model and put the map layers, tables and charts in the session.
5. The model writes the answer in the user's language. If it is worth saving (no error, no failed step, no question
   back to the user), it is stored. The backend keeps a snapshot for the answer's report.

### 6.2 The answer report (`GET /api/report/answer/{id}`)

![Answer report](diagrams/img/sequence_report.png)

A vision model writes the title, summary, findings and up to 3 recommendations from the question, the answer, the
tool results and the map image. `check_numbers` removes every sentence containing a number that is not in those
inputs. If the model fails, the report shows the data only. The user prints it or saves it as PDF.

### 6.3 Failure behaviour

| Failure | What the user sees |
|---|---|
| Groq rate limit on the main model | ⏳ notice; the question is answered by the fallback model |
| Both models limited | ⚠️ "Groq usage limit reached, wait a minute" (in the user's language) |
| An MCP server does not start or answer in 20 s | That server is marked unavailable in the status panel; the rest works |
| OpenStreetMap unreachable | An older saved download is used and its date is given; otherwise a clear message |
| PostGIS down | Banner «قاعدة البيانات المكانية غير متاحة» / "The spatial database is not available" |
| Place not found / ambiguous | The assistant asks which locality is meant |

---

## 7. Deployment view

```
Laptop (Docker Desktop)
├── container db    palgis-db         PostgreSQL 17 + PostGIS 3.6 + pgRouting   host port 127.0.0.1:5433
│     volume pg-data                  (seeded from db/seed/*.sql.gz on first start)
└── container app   palgis-assistant  Python 3.13: FastAPI + built React app + agent + 4 MCP servers (stdio)
      port 8000                       http://localhost:8000  (API docs: /docs)
      volumes  .:/app (project folder), hf-models (embedding model), docs-index (search index)
```

- `docker compose up --build` builds both images; the app waits until the database is healthy.
- On first start with an empty volume, the database loads the seed (`db/seed/`): locality outlines, facilities and
  roads for all of Palestine, and buildings for Ramallah & Al-Bireh. The app then loads the governorate outlines
  from `geo/data/` and builds the routing network in the background (about 20 s); route questions asked before that
  get a "road network is being prepared" message.
- The Groq key is read from `.env` (never committed). The app is meant for local use; it has no login.

---

## 8. Cross-cutting concepts

### 8.1 Coordinates and measurement
Geometry is stored in EPSG:4326 (longitude / latitude) and **measured in EPSG:32636** (UTM zone 36N, metres) with
`ST_Transform`. 1 dunam = 1,000 m². In Python, geometries are GeoJSON dicts; all geometry work is SQL in PostGIS.

### 8.2 Numbers come from code, not from the model
The model chooses tools and words. Counts, areas, distances, rates and percentages come from tools and SQL. Report
text written by the model is checked by `check_numbers` (sentences with unknown numbers are removed).

### 8.3 Rules answers only from retrieved passages
Rules questions use `search_documents` (hybrid: ChromaDB vectors with `multilingual-e5-base` + BM25 with light
Arabic stemming, merged by reciprocal-rank fusion). Answers cite «(المصدر: العنوان، صفحة …، المادة …)». If nothing
relevant is found (similarity below `DOCS_MIN_SIMILARITY`), the assistant says so instead of guessing.

### 8.4 Data honesty
- OSM results are called "mapped facilities" (المرافق المسجّلة على الخريطة): "not found" does not mean "does not exist".
- PCBS figures carry their year, type (census / projection / administrative) and source. Gaza figures are pre-war projections.
- Sample rows (if any) are labelled, and the interface shows a warning banner.
- Localities without an OSM outline use a 2 km circle around the PCBS centre, labelled "approximate".

### 8.5 Two languages
Every interface text is in `frontend/src/i18n/ar.ts` and `en.ts` (type-checked to match); every fixed backend message
exists in both languages. The answer language follows the question. Arabic is right-to-left.

### 8.6 Explainability (steps and reasons)
Every tool the model can call has an optional `reason` argument. Each logged step stores the model's reason and a
fixed bilingual explanation from `agent/tool_reasons.py`. The chat shows them under «كيف حصلنا على هذه النتيجة؟»
("How did we get this result?") with a «لماذا؟» (Why?) column; the answer report repeats them.

### 8.7 Saved results
| Cache | Key | Kept | Notes |
|---|---|---|---|
| Answer cache (`answer_cache` table) | SHA-256 of the question's meaning (task, kind of answer, PCBS codes, facility types, numbers), plus the map selection when the answer can depend on it, plus the language | 7 days | Invalidated when data, catalogue, system prompt, tools or `CACHE_VERSION` change; shared by all users |
| Step cache (`step_cache` table) | Step name + inputs + dates of the OSM downloads used | 7 days | Coverage gap, built-up, buildings near road, fastest route |
| OSM downloads (`osm_fetch`, `feature_fetch`) | Bounding box (any saved box that covers it) | 7 days | Older copy used if OSM is unreachable |

`SAVED_RESULTS=0` turns the two result caches off. `python -m geo.db --clear-cache` empties them.

### 8.8 Privacy and security
- No user accounts. Each browser gets a random session id (`X-Session-Id`); conversations live in memory and are
  forgotten after 12 hours unused.
- Sent to Groq: the question, the last 4 questions and answers, short tool summaries, and (for reports) the map image.
  No personal data is needed to use the system.
- The API key lives only in `.env` (git-ignored). The database password is a local development password, and the
  database port is bound to `127.0.0.1`.
- The model cannot run SQL: tools use fixed, parameterised queries.

---

## 9. Architecture decisions

| # | Decision | Alternatives considered | Why |
|---|---|---|---|
| D1 | LLM agent with tools; the model never computes | Let the model answer directly | Numbers must be correct and traceable |
| D2 | PostGIS for all geometry (since 2026-12-03) | Shapely / GeoPandas in Python | One engine, exact metric measurement, needed by pgRouting |
| D3 | MCP for data sources | Direct function calls | One protocol for ready-made and own servers; failures isolated |
| D4 | Reuse the existing `osm-mcp-server` | Write our own OSM server | Required by the brief; less code |
| D5 | Bulk OSM load from the Geofabrik extract (2026-12-08) | Tiled Overpass downloads | Overpass cut busy answers short (lost about half the schools); the extract is complete and takes ~2 min |
| D6 | pgRouting, fastest driving route (2026-12-05) | External routing API | Works offline on our data; we can state the limits |
| D7 | Groq `gpt-oss-120b`, fallback `gpt-oss-20b`, temperature 0 | Paid APIs, local models | Free, fast, good tool calling |
| D8 | Hybrid RAG (vectors + BM25) | Vectors only | Arabic legal terms and article numbers match better with keywords |
| D9 | Answer cache by meaning, exact key only | Similarity search over questions | A wrong reuse is worse than recomputing |
| D10 | Docker Compose with a seeded database | Manual install | One command on any laptop |
| D11 | Our own small read-only ArcGIS MCP server | An existing one | No established open-source ArcGIS REST MCP server was found |
| D12 | Overpass fallback next to `osm-mcp-server` | MCP server only | Its `search_category` drops features mapped as areas and gets HTTP 406 (no User-Agent); see [osm_tools.md](osm_tools.md) |

---

## 10. Quality and evaluation

| Check | How | Result |
|---|---|---|
| Unit tests | `pytest`: fake LLM, fake OSM, fake embeddings, real PostGIS | 104 tests, all passing |
| Tool choice | `scripts/run_eval.py`: 45 questions in 10 categories (`tests/test_questions.csv`) | 42/45 (93%) used the expected tool; target ≥ 85% |
| Numbers | Expected values from separate SQL queries (EPSG:32636); QGIS check planned | Examples: 11 schools within 500 m of the test point; Ramallah health gap 2,868 dunams = 12.8% at 1,000 m |
| Report text | `check_numbers` removes sentences with numbers not in the inputs | Automatic, on every report |

The 3 misses: D6 (a nonsense rules question answered "no documents" without searching), 23 (land use: the layer is
off, the model listed layers instead of querying the point – the answer was still correct), N2 (Hebron was
ambiguous, the model asked a question back while on the rate-limited fallback model). Results: `tests/results.csv`.

---

## 11. Risks, limitations and technical debt

| Item | Effect | Mitigation / next step |
|---|---|---|
| OSM completeness | Counts are "mapped facilities"; Gaza data may be out of date | Stated in every answer |
| Locality outlines | 310 of 459 localities use a 2 km circle (no OSM outline) | Labelled "approximate"; add official PCBS boundaries |
| 68 localities without a map point | Not in the locality list | Fill lat/lon in `pcbs_server/data/localities_review.csv` and re-run |
| Census 2017 | Only Ramallah & Al-Bireh governorate | Add other governorates' tables |
| East Jerusalem (J1) | Not covered | Not in PCBS locality tables or OSM governorate outlines |
| "Best place to build" | Based only on distance to existing facilities (coverage gap); no land use, slope, price or ownership | Stated in the answer; add GeoMOLG land use and population density later |
| Routing | Estimated times, no traffic, one-way streets and checkpoints ignored, Gaza ↔ West Bank refused | Stated in every route answer |
| GeoMOLG land use | Server built, switched off | Set `GEOMOLG_LANDUSE_URL` when a public service is available |
| Groq free tier | About 10–20 new questions per day per model at heavy use | Saved results; shorter prompt; paid tier |
| Temperature 0 | Reduces but does not remove variation in wording | Saved results give identical repeat answers |
| Sessions in memory | Lost on restart; single server | Fine for a local demo |

---

## 12. Glossary

| Term | Meaning |
|---|---|
| Agent | The LLM plus the tools it can call in a loop until it can answer |
| Coverage gap | Part of a study area farther than a set straight-line distance from every mapped facility |
| Dunam (دونم) | 1,000 m² |
| EPSG:4326 / EPSG:32636 | Longitude/latitude (storage, display) / UTM zone 36N in metres (measurement) |
| Locality (تجمع) | A PCBS statistical locality: city, town, village or refugee camp |
| MCP | Model Context Protocol: a standard way to expose tools to an LLM application |
| PCBS code | The Palestinian Central Bureau of Statistics identifier of a locality |
| pgRouting | PostgreSQL extension for shortest / fastest path on a road network |
| RAG | Retrieval-augmented generation: search documents, then answer from the passages found |
| RRF | Reciprocal-rank fusion: merges the vector and keyword search rankings |
| Study area (منطقة الدراسة) | The area an analysis runs on: a locality, a clicked point with a radius, or a drawn polygon |
| Saved result (⚡) | An answer reused from the answer cache instead of running the tools again |


# Build prompt — PalGIS Assistant: new React UI

## 1. Your role and how to work

You are a senior frontend engineer and product designer. Rebuild the PalGIS Assistant web UI in
`frontend/` into a polished, comprehensive, professional GIS decision-support interface. The
current UI works but looks like a basic prototype (see Section 3).

Before writing any code:
1. Read `CLAUDE.md`, `README.md`, `backend/main.py`, `backend/report.py`, `frontend/src/types.ts`,
   `frontend/src/api.ts`, `frontend/src/i18n.ts` and every file in `frontend/src/components/`.
2. Run the app (`docker compose up --build`, then http://localhost:8000) and click through every page.
3. Write a short plan: the component tree, the new libraries and why, and any backend change you
   need. **Stop and show me the plan before building.**

Then work in the phases in Section 10. After each phase, stop and report: what you built, how to
see it, screenshots if you can take them, and any assumptions. If something here is unclear or
conflicts with the existing code, say so and propose the simplest option. Do not silently invent
behaviour.

The team is three university students who must understand and present this code. Prefer clear,
well-named components and plain hooks over clever abstractions. Comment anything non-obvious.

---

## 2. Project context (do not change these)

- **Backend:** FastAPI in `backend/main.py`, served on port 8000. It also serves the built React app.
  Every request sends an `X-Session-Id` header (a random id the browser keeps).
  Endpoints: `GET /api/meta`, `GET /api/state`, `POST /api/ask`, `POST /api/area/locality|point|polygon|radius`,
  `POST /api/clear`, `POST /api/report`, `GET /api/report?lang=`, `GET /api/documents`, `GET /api/passage`, `GET /api/health`.
- **Keep the API contract.** Reuse the existing request and response shapes. You may add small,
  backward-compatible backend changes only if the UI truly needs them (for example a streaming
  endpoint or an extra field). List each one in your plan, and keep the existing tests passing.
- **Data rules the UI must respect** (from `CLAUDE.md`):
    - Never show SAMPLE PCBS data as official. Keep a clear but tasteful sample-data warning
      everywhere figures appear (header badge, report, stat cards).
    - OSM facilities are always "mapped facilities" (المرافق المسجّلة على الخريطة) that may be incomplete.
    - Every figure shows its source, year and type (census / projection / governorate-level).
    - Document answers show citations (title, page, article), and the user can open the full page text.
    - "© OpenStreetMap contributors" is always visible on the map and in the report.
    - The UI never crashes. Server down, rate limit (429), timeout and network errors all show a clear
      message in the current language, and the rest of the app keeps working.
- **Languages:** Arabic (default, right-to-left) and English (left-to-right), switchable at any time.
  Arabic is the primary audience. Design it RTL-first, then check LTR.
- **Pilot scope:** Ramallah and Al-Bireh only. Facility types: schools, health, pharmacies, parks/playgrounds.
  Do not add features outside the existing scope (no accounts, no data editing, no routing).

---

## 3. Problems in the current UI (fix all of them)

From the current screens:
1. Generic look: plain white cards, default spacing, weak typography and hierarchy; it reads as a demo.
2. The answer text shows raw model citation markers like `【locality_report】`. Strip any
   `【…】` / `[tool_name]` markers before rendering. Better still, turn tool references into small
   "source" chips linked to the tool log.
3. Answers are walls of text. Key numbers are not visually separated from the explanation.
4. The map, the table and the answer are not linked: clicking a table row or a facility in the
   answer does nothing on the map, and the reverse.
5. The table under the map is long and unstructured: no search, no filter by type, no sorting
   indicators, no paging, and there are duplicate-looking names.
6. The report page is an iframe-like block with a long scroll, small type, and a list of
   "184 more facilities" text. The map and chart in the report are static images with weak styling.
7. The study area is only a small caption line. The user cannot easily see or change what area,
   radius or drawn polygon is active.
8. The "Send" button looks disabled. There is no keyboard hint, no "thinking" state showing which
   tools are running, and no way to stop or retry.
9. The tool log («كيف حصلنا على هذه النتيجة؟») is a plain table. It is the project's core
   transparency feature and deserves a clear, readable timeline.
10. The legend covers part of the map. Layer visibility is only in the sidebar, far from the map.
11. No real empty states, loading skeletons, or error states. Server status is hidden in a collapsed panel.
12. It does not work well on narrow screens (laptops at 1280 px, tablets).

---

## 4. Design direction

- **Feel:** a modern, calm, trustworthy government/GIS analytics tool. Think of a clean planning
  dashboard: generous whitespace, clear hierarchy, restrained colour, data first.
- **Brand palette:** a deep blue primary (keep close to the current `#1f5fbf`), neutral greys,
  and semantic colours used consistently everywhere: schools blue, health red, pharmacies green,
  parks dark green, coverage gap red, served area translucent green, warnings amber.
  All text meets WCAG AA contrast.
- **Typography:** an Arabic-first font pair, for example IBM Plex Sans Arabic or Noto Kufi Arabic for
  headings and Noto Naskh Arabic or IBM Plex Sans Arabic for body, with Latin fallbacks. Self-host the
  fonts (from npm `@fontsource/...`), so the app does not depend on Google Fonts at runtime. Use
  tabular figures for numbers.
- **Numbers:** format with `Intl.NumberFormat` for the current locale (`ar-PS` or `en`). Let the
  team choose Arabic-Indic (٤٧٬٠٢١) or Western digits in Arabic mode with a single setting;
  default to Western digits.
- Light theme first. A dark theme is a nice-to-have (Phase 6), not required.

### Suggested stack additions (justify in your plan; change if you have a better simple option)
- **Tailwind CSS v4** with logical properties (`ms-`, `me-`, `ps-`, `pe-`, `start-`, `end-`), so RTL
  and LTR work without duplicate styles.
- **shadcn/ui** (Radix primitives) for accessible dialogs, sheets, tabs, tooltips, dropdowns, toasts,
  command palette. Copy only the components you use.
- **lucide-react** for icons.
- **TanStack Query** for server state (meta, state, documents), with retries and loading/error states.
- **TanStack Table** for the data table (sorting, filtering, paging, column visibility).
- Keep **react-leaflet**, **leaflet-geoman** and **Recharts** unless you have a strong reason to switch.
- **Vitest + React Testing Library** for unit tests, and **Playwright** for one end-to-end smoke test.

---

## 5. Layout

### App shell
- **Top bar:** logo and name, a page switcher (Assistant · Report · Documents), the active study area
  as a clickable chip (opens the study-area panel), a sample-data badge (amber, with a tooltip
  explaining), a server-status indicator (green/amber/red dot with a popover listing each MCP server,
  the database and the Groq model), and the language toggle.
- **Assistant page, desktop (≥ 1280 px):** three regions. The chat panel is on the start side
  (right in Arabic), about 420–480 px wide and resizable. The map fills the rest. A results drawer
  sits at the bottom of the map area and can be collapsed, half-open or full-height.
- **Tablet and laptop (768–1279 px):** chat and map side by side with a narrower chat; results
  drawer as tabs.
- **Narrow (< 768 px):** tabs or a segmented control for Chat / Map / Results; the composer stays
  fixed at the bottom.
- The left sidebar from the current UI goes away. Its controls move to where they are used:
  locality, radius and drawing go to the study-area panel; facility types go to the map layer control;
  report and clear go to the chat header.

---

## 6. Features by area

### 6.1 Study-area panel (a popover or side sheet)
- Three modes, as a segmented control: **Locality** (searchable combobox of localities with Arabic
  and English names and governorate), **Point + radius** (instructions, current coordinates, radius
  slider with number input, 50–5000 m), **Draw area** (start drawing, clear, area in dunams).
- Show the boundary source and an "approximate boundary" badge when it applies.
- Changing the area calls the existing `/api/area/*` endpoints and updates the map immediately.

### 6.2 Chat
- Message bubbles with clear user vs. assistant styling, timestamps and the model used.
- Assistant answers render Markdown safely (no raw HTML). Strip raw citation markers (Section 3.2).
- **Key figures card:** when an answer's view includes figures (population, counts, rates, gap %),
  show them as compact stat chips above or below the text, each with its source and year in a tooltip.
- **Citations ("المصادر"):** compact chips with title, page and article. Clicking one opens a side
  sheet with the full page text (from `/api/passage`), the cited passage highlighted, and the source link.
- **"How did we get this result?":** a collapsible vertical timeline. Each step shows an icon per
  server (OSM, PCBS, Docs, ArcGIS, PostGIS/helpers), the tool name in plain language, the inputs,
  a one-line result, and the duration. Show the total time and number of tool calls.
- **Composer:** auto-growing textarea, Enter to send, Shift+Enter for a new line, a clearly
  enabled Send button, a character limit hint, and a "Stop" button while waiting (cancel the
  request on the client).
- **Waiting state:** a typing indicator with rotating friendly status lines ("reading the population
  tables…", "finding mapped health facilities…"). If you add a streaming endpoint (see Phase 5),
  show the real tool calls live as they happen.
- **Message actions:** copy answer, retry, "show on map" (re-applies that answer's layers), and
  "open report" when `has_report` is true.
- **Notices** (rate limit / fallback model / source unavailable) as inline callouts, not plain text.
- **Example questions** on first load: a grid of cards grouped by Facilities, Statistics,
  Combined analysis and Rules documents, each with an icon. Clicking one sends it. Questions that
  need a point say so and switch the map to point mode.
- **Follow-up suggestion chips** after an answer (e.g. «غيّر المسافة إلى 800 متر», «قارن مع البيرة»,
  «أعطني تقريراً»), chosen from simple rules on the last tools used. No extra LLM calls.

### 6.3 Map
- Basemap switcher: OSM standard, a light/grey basemap, and satellite if a free no-key source exists
  (otherwise skip satellite and say so). Always keep "© OpenStreetMap contributors".
- Layers: study area (outline), served area (translucent green), coverage gap (red, hatched or
  semi-transparent), facility markers by type. A compact, collapsible **layer and legend control** on
  the map with toggles and counts per layer, which replaces the sidebar checkboxes.
- **Markers:** custom SVG pins per facility type (not default Leaflet icons). Cluster markers when
  zoomed out (`react-leaflet-cluster` or similar). Hover shows the name; click opens a styled popup:
  name (Arabic and English when available), type, distance, and the OSM id as a link to openstreetmap.org.
- **Linking:** hovering or selecting a table row highlights and pans to the marker; clicking a marker
  highlights its table row. Facilities named in an answer can be clicked to fly to them.
- Click to set a point (with a crosshair cursor in point mode), draw polygons with geoman, a radius
  circle preview, a scale bar, zoom-to-study-area and zoom-to-results buttons, and a full-screen toggle.
- Fit bounds to the new results after every answer, with a smooth animation.
- Gap layer tooltip: gap area in dunams and % of the study area, and the distance used.

### 6.4 Results drawer (bottom of the map)
Tabs, each with a count badge:
- **Facilities:** TanStack Table with search, type filter chips, sortable columns (name, type,
  category, distance), paging or virtual scrolling, column visibility, CSV export with an Arabic-safe
  BOM, and row ↔ marker linking. Mark facilities with no name as "unnamed" (بدون اسم) in muted text.
- **Statistics:** PCBS figures as cards or a table with value, unit, year, type badge
  (census / projection / governorate), and source link.
- **Chart:** the Recharts chart for the current view (population trend line, per-1,000 comparison
  bars, population-change bars). Arabic-aware axes and tooltips, locale number formatting,
  semantic colours, a title, a source note, and a "download PNG" button.
- **Comparison:** when two localities are compared, a side-by-side card layout with the
  difference highlighted.

### 6.5 Report page
Rebuild the report as a real React page using the same data the backend uses (add a JSON
endpoint such as `GET /api/report/data` if one does not exist; keep the existing HTML endpoint working).
- An A4-proportioned "paper" layout centred on a grey background, with a toolbar on top:
  language, download HTML, print / save as PDF.
- Content: title, locality, governorate, date. A sample-data banner when it applies. A row of stat
  cards (population and type, change %, counts and per-1,000 rates by type, health gap %). A live
  interactive map (non-draggable) with the gap and facilities. The population chart.
  Up to 3 preliminary recommendations, each tied to its figure. A facilities summary by type (counts),
  with the full list collapsed or on a second page. The "Data sources and limitations" box.
- **Print CSS:** `@page A4`, hide the toolbar and app chrome, avoid breaking cards across pages,
  keep the map and chart readable in print. The one-page summary must fit on page 1.
- Empty state when there is no report yet: explain how to make one, with a button.

### 6.6 Documents page
- Cards or a table of indexed documents: title, issuer, year, type badge, scope, page count, link.
- The indexing report: flagged scanned pages and skipped files, as warning badges.
- A search box that calls the existing search through the agent, or a direct endpoint if you add one,
  showing passages with title, page and article.
- An empty state explaining how to add PDFs (`docs_server/documents/` + `catalogue.csv`).

### 6.7 System states (all pages)
- Loading skeletons for meta, state and documents.
- Error boundaries per region (map, chat, results), so one failure does not blank the app.
- Toasts for transient events (area changed, report ready, CSV downloaded).
- A clear banner when the backend or database is unreachable (503), with a retry button.
- Rate-limit (429) and fallback-model notices shown in the chat as callouts.

---

## 7. RTL and internationalisation

- Put every user-facing string in `frontend/src/i18n.ts` (or split it into `locales/ar.ts` and
  `locales/en.ts`). No hard-coded strings in components.
- Set `dir` and `lang` on `<html>` when the language changes. Use logical CSS properties only.
- Mirror direction-dependent icons (arrows, chevrons, drawer handles) in RTL. Do not mirror the map,
  charts' time axes, or numbers.
- Charts: in Arabic, keep time axes reading left-to-right (2017 → 2026) but use Arabic labels.
- Test every page in both languages at 1440 px, 1280 px, 768 px and 390 px wide.

---

## 8. Accessibility and quality

- Keyboard navigation for everything (composer, chips, table, dialogs, layer control). Visible focus rings.
- ARIA labels on icon buttons, `aria-live="polite"` for new answers and status messages.
- Respect `prefers-reduced-motion`.
- Colour is never the only signal: facility types also differ by icon shape.
- Performance: lazy-load the report and documents pages, memoise heavy map layers, and keep the
  initial JS bundle reasonable (report the size after `vite build`).
- TypeScript strict mode, no `any` in new code, ESLint with the React hooks rules.

---

## 9. Structure (suggested)

```
frontend/src/
  app/            App shell, router (react-router or a simple state switch), providers
  api/            api client (keep X-Session-Id handling), TanStack Query hooks
  components/ui/  shadcn/ui primitives you actually use
  features/
    chat/         ChatPanel, MessageList, Message, Composer, Citations, ToolTimeline, ExampleQuestions
    map/          MapView, LayerControl, FacilityMarker, StudyAreaLayer, GapLayer, DrawControls
    study-area/   StudyAreaPanel
    results/      ResultsDrawer, FacilitiesTable, StatsPanel, ChartPanel, ComparisonPanel
    report/       ReportPage, ReportPaper, print.css
    documents/    DocumentsPage, PassageSheet
    system/       StatusIndicator, SampleBadge, ErrorStates, Toasts
  i18n/           ar.ts, en.ts, useT()
  lib/            formatters (numbers, distances, dunams), stripCitationMarkers, colours
  types.ts
```

---

## 10. Phases (stop and report after each)

| Phase | Deliverable | Done when |
|---|---|---|
| 1. Plan | Component tree, libraries, backend changes (if any), screenshots of the current UI | I approve the plan |
| 2. Foundation | Tailwind + shadcn/ui set up, fonts, design tokens, i18n structure, app shell with top bar, page switching, language toggle, status indicator, sample badge | Both languages render the shell correctly at all four widths |
| 3. Chat + study area | Chat panel, composer, example questions, message rendering with marker stripping, citations sheet, tool timeline, notices, follow-up chips, study-area panel | The demo questions work from the new chat |
| 4. Map + results | New map with custom markers, clustering, layer/legend control, basemaps, linking, results drawer with table, stats, chart, comparison | Map ↔ table linking works; CSV export opens correctly in Excel with Arabic |
| 5. Report + documents | React report page with print CSS, documents page, optional streaming of tool calls (only if simple; propose it first) | The Ramallah report prints on A4 with the summary on page 1 |
| 6. Polish + tests | Loading/empty/error states everywhere, accessibility pass, optional dark theme, Vitest tests for formatters, marker stripping, i18n and key components, one Playwright smoke test of the demo scenario | `npm run build` succeeds, tests pass, `docker compose up --build` serves the new UI |

---

## 11. Acceptance: the demo scenario must work end to end, in Arabic and English

1. Ask «أعطني تقريراً عن رام الله، وحدد المناطق التي تبعد أكثر من كيلومتر عن أقرب مركز صحي».
   See a short answer with key-figure chips, mapped health facilities, green served areas and red gaps,
   the facilities table, the 2026 projected population with source, and no raw `【…】` markers.
2. Type «غيّر المسافة إلى 800 متر» (or click the suggestion chip). The gap updates without asking for the place.
3. Type «قارن مع البيرة». Get the comparison panel and chart.
4. Ask «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟». Get an answer with citation chips; open the cited page.
5. Open the report. It looks professional on screen and prints on A4.
6. Stop the OSM server (set `"enabled": false` in `mcp_servers.json` and restart). The app shows a clear
   "OpenStreetMap source unavailable" message, and statistics questions still work.

---

## 12. Do not

- Do not change the agent, MCP servers, prompts or geometry logic, except small backward-compatible
  API additions you listed in the plan and I approved.
- Do not remove the sample-data warnings, the OSM attribution, the citations or the tool log.
- Do not add external services that need API keys, analytics or tracking.
- Do not load fonts, map libraries or icons from CDNs at runtime if an npm package exists
  (map tiles from OSM are fine).
- Do not hard-code text in components; all text goes through i18n.
- Do not write long, abstract code. Three students must be able to explain every component.


# PalGIS Assistant – User guide

For planners and anyone using the app. No GIS knowledge is needed.
To install and start the app, see [setup_guide.md](setup_guide.md) (one command: `docker compose up --build`).

## 1. First steps

1. Open <http://localhost:8000>.
2. Choose the language with the **English / العربية** button at the top. It changes the interface, the answers and
   the reports. You can also simply ask in either language: the answer follows the language of the question.
3. Type a question in the chat box («اكتب سؤالك هنا…» / "Type your question here…") and press **Send / إرسال**.

Try: «كم عدد المدارس في نابلس؟» or "Show the areas in Ramallah more than 1 km from the nearest health centre".

## 2. The screen

| Part | What it does |
|---|---|
| **Study area** panel (منطقة الدراسة) | Search and choose a locality, set the radius around a clicked point, choose facility types for the map |
| **Map** (الخريطة) | Shows the study area, facilities, coverage gaps (red), buildings, roads and routes. A legend explains the colours |
| **Chat** (المحادثة) | Your questions and the answers, with sources and the steps taken |
| **Table and chart** | The numbers behind the answer; **⬇️ Download the table (CSV)** |
| **Pages**: Assistant · Report · Documents | The locality report page and the list of indexed regulations |
| **System status** dot | Green = all services running. Click it to see each data source and the language model |

## 3. Choosing where to ask about

You can name the place in the question («في جنين»), or set the study area on the map first:

| Study area | How |
|---|---|
| A locality | Name it in the question, or search for it in the Study area panel |
| A point with a radius | Click the map, then set the radius (50–5,000 m). Useful for "nearest" questions |
| Your own area | Use the drawing tools (top-left of the map) to draw a polygon or rectangle |
| Route points | Click **🧭 Route between two points**, click A then B, then **Find the fastest route** |

About two thirds of localities have no outline in OpenStreetMap. For them the study area is a **2 km circle around
the locality centre**, marked "approximate".

## 4. What you can ask

| Topic | Examples |
|---|---|
| Facilities (schools, health, pharmacies, parks) | «ما هي الصيدليات في البيرة؟» · "How many schools are in Tubas?" |
| Nearest facility | (click a point) «ما أقرب مركز صحي إلى هذه النقطة؟» |
| Coverage gaps / where to build | «حدد المناطق في الخليل التي تبعد أكثر من كيلومتر عن أقرب مركز صحي» · «أين أفضل مكان لبناء مدرسة في جنين؟» · then «غيّر المسافة إلى 800 متر» |
| Population (PCBS) | "Population of Bethlehem in 2026" · «كيف تغيّر عدد سكان نابلس بين 2017 و2026؟» |
| Comparisons and rates | «قارن عدد الصيدليات لكل 1000 نسمة بين رام الله ونابلس» |
| Buildings and roads | «كم عدد المباني في البيرة؟» · «كم مبنى يقع ضمن 100 م من شارع الإرسال؟» |
| Fastest route | "Fastest route from Nablus to Ramallah" · «أقصر وقت من هذه النقطة إلى أقرب مستشفى» |
| Rules and regulations | «ما هي نسبة البناء المسموحة في منطقة سكن ب؟» · "What are the parking requirements for a shop?" |
| Report | «أعطني تقريراً عن قلقيلية» |

Follow-up questions work: the assistant remembers the last 4 questions and answers.
If a place name is ambiguous (two villages with the same name), the assistant asks which one you mean.

## 5. Reading an answer

- **The answer** gives the numbers with their units, year and source.
- **📚 Sources** (المصادر): for rules questions, the document title, page and article. Click to read the page.
- **How did we get this result?** (كيف حصلنا على هذه النتيجة؟): every step, its inputs, a short result, the time
  taken, and **Why?** (لماذا؟): the reason the step was needed.
- **⚡ Saved result** (نتيجة محفوظة): the same question, or one with the same meaning, was answered in the last 7 days,
  so the saved answer is shown at once. Click **Recompute** (إعادة الحساب) to work it out again with the latest data.
- **⏳ notice**: the main language model was busy, so a smaller backup model answered.

## 6. Reports

| Report | How to get it | Content |
|---|---|---|
| **Answer report** | The 📄 link under any answer: "Report of this answer (print or save)" | Question, AI-written summary and findings, map, table, chart, up to 3 recommendations, steps with reasons, sources, data notes |
| **Locality report** | Ask «أعطني تقريراً عن …», or click **📄 Report** in the Study area panel | Population trend, facility counts and rates, health coverage gap, map, chart, recommendations |

Use **🖨️ Print / save as PDF** on the report page. **✨ Rewrite with AI** writes a new text. Any number in the AI
text that does not come from the data is removed automatically.

## 7. Good to know (limits)

- **"Mapped facilities"**: facilities come from OpenStreetMap. If something is not found, it may exist but not be
  mapped. Data in Gaza may not reflect the current situation.
- **Population** figures are PCBS projections (2017–2026); Gaza figures are pre-war projections. Census 2017
  details are available for Ramallah & Al-Bireh only.
- **Distances** for gaps and "nearest" are straight-line distances.
- **"Best place to build"** answers show the areas farthest from existing facilities (the coverage gap). They do
  not consider land use, slope, land price, ownership or zoning: use them as a first screening only.
- **Routes** are estimates by car: no traffic, no checkpoints or closures, one-way streets not considered.
  Routes between Gaza and the West Bank are not possible (the road networks are not connected).
- **Not covered**: East Jerusalem (J1), land parcels, walking or public-transport routes, neighbourhoods.
- **Land use** from GeoMOLG master plans is not available yet.
- If you see «⚠️ تم تجاوز حدّ الاستخدام لدى Groq» ("Groq usage limit reached"), wait a minute and ask again.
  Saved answers still work.

## 8. Problems

| You see | Do this |
|---|---|
| "The PalGIS server cannot be reached" | The app is not running: start it with `docker compose up` |
| "The spatial database is not available" | Start the database: `docker compose up -d db` |
| A data source shows "Error" in System status | Other features still work; tell the team (`scripts.check_servers`) |
| The map is grey | Map tiles need an internet connection |
| A wrong or old answer marked ⚡ | Click **Recompute** |
| Start over | **🗑️ Clear the conversation** |
