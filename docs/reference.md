# PalGIS Assistant – Reference

Exact facts to look up: tools, API, database, settings, commands and defaults.
For explanations, see the [system design](system_design.md).

Contents: [Tools](#1-tools-the-model-can-call) · [MCP servers](#2-mcp-servers) · [HTTP API](#3-http-api) ·
[Database](#4-database-tables) · [Data files](#5-data-files) · [Settings](#6-settings-env) ·
[Commands](#7-commands) · [Defaults](#8-defaults-and-fixed-values)

---

## 1. Tools the model can call

20 tools in total: 14 written by us and 6 PCBS tools. Every tool also takes an optional `reason` (one sentence: why
this step is needed).

**Analysis tools** (`agent/tools.py`)

| Tool | Inputs | What it does |
|---|---|---|
| `set_study_area` | `locality_name` | Sets the study area to a locality (OSM outline, or an approximate 2 km circle) |
| `spatial_associations` | `categories?`, `target?`, `radius_m=500` (250 / 500 / 1,000) | Weighted (inverse-distance) Apriori co-occurrence rules that beat chance, and optional candidate points from the imported OSM business snapshot; full evidence on the Associations page |
| `site_finder` | `business`, `radius_m?` (500, retried at 1,000) | Ranks the top 10 points (≥ 500 m apart) to open a new business: a point must match an association rule for it and have none within 100 m; score = weighted rules, distance to competitors and main roads, master-plan zoning, building density (`geo/site_selection.py`, plan in [site_selection_plan.md](site_selection_plan.md)); never answer-cached |
| `find_facilities` | `facility_type`, `radius_m?` | Lists and counts mapped facilities in the study area, draws them |
| `nearest_facilities` | `facility_type`, `n=3` | The n nearest facilities to the clicked point (or the locality centre), straight-line metres |
| `coverage_gap` | `facility_type?`, `distance_m?` | Parts of the area farther than the distance from every facility: dunams and %, drawn in red |
| `built_up` | `include` = both / buildings / roads | Building count and footprint (dunams, %), road length per class (km) |
| `buildings_near_road` | `distance_m=100`, `road_name?` | Buildings within a distance of a named road (or the route / nearest road) |
| `fastest_route` | `to_place?`, `from_place?`, `to_facility_type?` | Fastest driving route on mapped roads: km, estimated minutes, street list |
| `facility_rates` | `localities[]`, `facility_types?` | Facility counts and facilities per 1,000 residents; compares localities |
| `locality_report` | `locality_name?` | Builds the one-page locality report |
| `search_documents` | `query`, `municipality?`, `doc_type?` | Searches the regulations (calls the docs MCP server); returns cited passages |
| `geomolg_at_point` | `layers?` | Official GeoMOLG data at the clicked point (arcgis MCP server): master-plan zone with its building rules, Area A/B/C, agricultural value, reserve, land cover |
| `geomolg_in_area` | `layer` | One official GeoMOLG layer in the study area: dunams and % per class (counts for archaeological sites), drawn on the map |

`facility_type` is one of `schools`, `health`, `pharmacies`, `parks` (OSM tags in `geo/osm_fallback.py`).
GeoMOLG `layer` is one of `landuse`, `abc_areas`, `agri_value`, `reserves`, `land_cover`, `archaeology`, `buildings`
(the rows of `arcgis_server/layers.csv`). `built_up` uses the GeoMOLG `buildings` layer by itself when OpenStreetMap
has no mapped buildings in the area or is unavailable.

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

**ArcGIS tools** (`arcgis_server/server.py`): `list_geomolg_layers`, `geomolg_at_point(lat, lon, layers?)`. Not
given to the model directly: our `geomolg_at_point` calls the server's, and `geomolg_in_area` downloads features
with `arcgis_server/geomolg.py` (thousands of features are too big for an MCP answer). Every GeoMOLG request carries
a token, obtained in order: a GeoMOLG account (`.env`), a ready `GEOMOLG_TOKEN`, or — with neither — the open
viewer's public token (`GEOMOLG_PUBLIC`, no account). When the live service is closed, the master-plan land-use
layer is answered from the offline `master_plan` snapshot (`arcgis_server/fallback.py`).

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
| `arcgis` | `arcgis_server/` | 2 (above) | No – used inside our GeoMOLG tools |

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
| GET | `/api/associations/categories` | – | The 12 business categories (key, Arabic / English name) |
| POST | `/api/site/rerank` ● | `{weights: {rules, competition, roads, zoning, buildings}, preset?}` | Ranks the last `site_finder` result again with new weights (no database, no LLM); also updates that answer's report snapshot |
| POST | `/api/associations/analyze` ● | `{categories[], radius_m?, target?, min_support?, min_confidence?, min_lift?, min_count?}` | Weighted Apriori rules (chance-tested) and candidate points for the current study area (not answer-cached) |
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
| `master_plan` | Offline snapshot of the GeoMOLG master-plan land-use layer; used only when the live service is unavailable (reference data, not a cache) | 57,118 |
| `business_snapshots` | One row per imported OSM category snapshot for association analysis: download / import times, source URL, catalog version, coverage | – |
| `business_points` | Mapped points of the 12 categories in a snapshot: OSM id, category, names, original tags, representative point | hairdressers/salons 203 (latest snapshot) |

The seed (`db/seed/*.sql.gz`) holds `boundaries`, `osm_fetch`, `facilities`, `feature_fetch`, `buildings` and `roads`. `regions` is loaded from `geo/data/palestine_regions.geojson` and the routing network is built by the app on start; the two cache tables start empty. `master_plan` is loaded once from `cache/master_plan.gpkg` by `python -m scripts.load_master_plan` (not in the seed; `--clear-cache` does not touch it). `business_snapshots` / `business_points` are imported by `python -m scripts.load_businesses` (not in the seed; `--clear-cache` does not touch them — they are reference data, separate from the OSM request caches).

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
| `tests/test_questions.csv`, `tests/results.csv` | The 50 evaluation questions and the latest results |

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
| `GEOMOLG_USERNAME`, `GEOMOLG_PASSWORD` | empty | GeoMOLG account (in `.env` only): the app logs in and renews its token by itself |
| `GEOMOLG_REFERER` | `https://palgis.local` | The Referer our tokens are tied to (sent with every GeoMOLG request) |
| `GEOMOLG_TOKEN` | empty | A ready token instead of the account (expires, not renewed) |
| `GEOMOLG_PUBLIC` | `1` | With no account and no token, fall back to the open viewer's public token (cached 1 h, re-fetched on 498/499). `0` turns it off (the tests do, to stay offline). Only when this is off **and** there is no account/token does GeoMOLG say "not available" |
| `GEOMOLG_PUBLIC_CONFIG_URL` | the open GeoMOLG viewer's site config (`…/Geocortex/…/map?f=json`) | Where the public token is read from |
| `GEOMOLG_URL` | `https://orthophotos.geomolg.ps/adaptor/rest/services` | GeoMOLG ArcGIS REST services folder |
| `GEOMOLG_TOKEN_URL` | `GEOMOLG_URL` with `/rest/services` → `/tokens/generateToken` | GeoMOLG token service (login) |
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
| Evaluation (50 questions → `tests/results.csv`) | `python -m scripts.run_eval` (`--only N1 N2`, `--output <csv>`, `--model …`) |
| Import the OSM business snapshot (Associations page) | `python -m scripts.load_businesses` (`--force` re-downloads the Geofabrik extract) |
| Evaluate associations (west / east holdout) | `python -m scripts.evaluate_associations --locality-key 301810 --target hairdressers` |
| Ask from the command line | `python -m agent.cli "كم عدد الصيدليات في البيرة؟"` |
| Database status / clear saved OSM data and results | `python -m geo.db` / `python -m geo.db --clear-cache` |
| Load OSM facilities, roads, routing network (Geofabrik) | `python -m scripts.load_osm` (`--force`, `--buildings <governorate>`, `--boundaries`, `--outlines`) |
| Load the GeoMOLG master-plan offline snapshot | `python -m scripts.load_master_plan` (reads `cache/master_plan.gpkg` → `master_plan` table) |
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
| Association analysis | radius 500 m (choices 250 / 500 / 1,000) · weight min(1, 50 m / d) · min weighted support 1% · min weighted confidence 30% · min lift 1.0 · min 5 businesses · must beat 20 shuffles · itemsets up to 3 categories · candidates every 100 m (≤ 4,000), none within 100 m · caps 250 km², 45 s |
