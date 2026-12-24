# CLAUDE.md — PalGIS Assistant

Notes for Claude (and teammates) working on this repo. Read this before changing code.

## What this is
AI assistant (Arabic and English) giving spatial answers and one-page reports about Palestinian localities.
Coverage: **all of Palestine** (West Bank + Gaza Strip, the ~460 PCBS localities that have a map point; was a
Ramallah / Al-Bireh pilot until 2026-12-08). University project: 3 students, little GIS experience, 2-week deadline.
Source of truth for scope: `docs/` + the build prompt and `ERD-01 PalGIS Assistant v0.3.pdf` (project root).

## Golden rules (do not break)
1. **Simple, beginner-readable code.** Short functions, comments, no clever abstractions. Every file must be explainable in a demo.
2. **The LLM never computes numbers.** Distances, areas, rates, % come from tools/`geo/helpers.py` only.
3. **Measure in EPSG:32636 (UTM 36N)** (PostGIS `ST_Transform`), display in EPSG:4326. 1 dunam = 1,000 m². Geometries in Python are GeoJSON dicts.
4. **Never present SAMPLE data as real PCBS data.** Sample rows have `source_title = "SAMPLE — replace with official PCBS figures"`; the UI shows a warning banner while any exist.
5. **Rules/regulations answers only from retrieved passages**, cited as «(المصدر: [title_ar]، صفحة [page]، المادة [article])». Never invent titles, pages or articles.
6. **OSM data = "mapped facilities"** (المرافق المسجّلة على الخريطة); may be incomplete. "Not found" ≠ "does not exist".
7. **Out of scope:** parcels, walking / public-transport routing, live traffic, checkpoints / closures, neighbourhoods, user accounts,
   data editing, East Jerusalem (J1: not in the PCBS locality tables, not in the OSM governorate outlines). Ask before adding layers or features. (PostGIS was added on 2026-12-03 as the geometry engine; keep geometry in SQL, don't bring back Shapely/GeoPandas/pyproj.
   OSM buildings and roads were added on 2026-12-04 for counts, areas and lengths.
   Fastest DRIVING route was added on 2026-12-05 with pgRouting (`geo/routing.py`): estimated time from speeds per road
       class, no traffic, one-way streets not considered — always say so. Since 2026-12-08 it also says routes ignore
   checkpoints and closures, Gaza ↔ West Bank routes are refused (networks not connected), and OSM in Gaza may be out of date.
   Official GeoMOLG layers (Ministry of Local Government) were added on 2026-12-10: only the rows of
   `arcgis_server/layers.csv`. GeoMOLG also has parcels, checkpoints, settlements… — out of scope, do not add them.
   Spatial association analysis (Apriori co-occurrence rules + candidate areas for a new business) was added on
   2026-12-17: `geo/association.py` + `geo/business_categories.py`, imported by `scripts/load_businesses.py` into the
   `business_snapshots` / `business_points` tables; the Associations page + `/api/associations/*` + the
   `spatial_associations` tool. A separate engine (no LLM, no Groq); evidence of mapped OSM co-occurrence only
   (never demand or profit), never answer-cached, snapshot kept separate from the request caches.
   Site finder was added on 2026-12-19 (`geo/site_selection.py`, `site_finder` tool, `POST /api/site/rerank`,
   `features/site-finder/SitePanel.tsx`): top 10 points for a new business = sample points matching a rule for it with
   none within 100 m, scored by rules + competitors + main roads + master-plan zoning + buildings with preset weights and
   sliders. Population is never scored or sent to the model for this tool. Plan: `docs/site_selection_plan.md`.
   Since 2026-12-22 the rules are always LEARNED from the big West Bank cities (PCBS 2026 population ≥ 40,000 with a
   real outline; `geo/city_rules.py`, stored baskets in `city_idw_baskets`, built by `scripts/build_city_rules.py`)
   and only APPLIED to the study area, so small places are not too small. `rule_source="local"` is kept only for the
   holdout audit. Since 2026-12-24 the grid is gone: each mapped business is a basket weighted by inverse distance
   (`min(1, 50 m / d)`, 0 beyond the 250 / 500 / 1,000 m radius), weighted Apriori, and a rule is kept only if it
   beats the same rule in 20 shuffles of the city categories; defaults support 1%, confidence 30%, count 5.)
8. **No secrets in code.** `GROQ_API_KEY`, `GEOMOLG_USERNAME` / `GEOMOLG_PASSWORD` and `GEOMOLG_TOKEN` live only in `.env` (git-ignored).
9. Don't hard-code tool names of external MCP servers without checking them (`scripts/check_servers.py`).
10. The app must keep running if OSM, ArcGIS or Groq fails — return a clear message (in the user's language), never crash.
11. **Two languages everywhere.** Every UI text goes in BOTH `frontend/src/i18n/ar.ts` and `en.ts` (TypeScript checks they match); every fixed
    backend message in both languages (`agent.agent.MESSAGES`, `backend/report.py` LABELS, `tools.recommendations`).
    Data sent to the app (`S.view`) is language-neutral: keys + both names (`name`/`name_en`), never translated labels.

## Architecture
```
frontend/ (React + TypeScript + Vite + Tailwind v4 + shadcn/ui; Leaflet map + Geoman drawing, Recharts,
           react-markdown, TanStack Query; AR RTL / EN LTR; UI redesign plan: docs/ui_redesign/plan.md)
  └─ HTTP /api ─ backend/main.py (FastAPI; sessions by X-Session-Id header; serves frontend/dist at /)
       └─ agent/agent.py  PalGISAgent: ChatGroq + LangChain create_agent (max 6 tool calls)
          (Groq free tier ≈ 8,000 tokens per request: system prompt + tool schemas ≈ 5,400 already. Keep tool
           replies short. A 413 "request too large" retries once without history, then a clear message;
           previous answers are cut to 600 chars.)
       ├─ agent/mcp_hub.py   starts the 4 MCP servers once (stdio), keeps sessions open on a background loop
       ├─ agent/tools.py     analysis tools the LLM calls: set_study_area, spatial_associations, site_finder, find_facilities,
       │                     nearest_facilities, coverage_gap, built_up, buildings_near_road, fastest_route,
       │                     facility_rates, locality_report, search_documents, geomolg_at_point, geomolg_in_area
       ├─ geo/association.py  spatial association engine (Apriori baskets in PostGIS); categories in geo/business_categories.py
       ├─ agent/osm_data.py  facilities from OSM MCP `search_category` + geo/osm_fallback.py (areas), cached
       ├─ agent/built_data.py buildings + roads from Overpass (geo/osm_fallback.py), cached in PostGIS
       └─ PCBS MCP tools bound directly (wrapped for logging)
MCP servers (mcp_servers.json):
  osm    existing PyPI osm-mcp-server 0.1.1 (do not rewrite) — see docs/osm_tools.md
  pcbs   pcbs_server/server.py  (6 tools, CSVs in pcbs_server/data/)
  docs   docs_server/server.py  (RAG: ChromaDB vectors + BM25, RRF fusion; 3 tools)
  arcgis arcgis_server/server.py (small custom; official GeoMOLG layers via arcgis_server/geomolg.py; needs a GeoMOLG login)
geo/helpers.py  geometry as SQL in PostgreSQL + PostGIS (geo/db.py: connection + tables); GeoJSON dicts in/out
geo/routing.py  fastest route: roads cut into pieces (road_edges/road_nodes, built once per download), pgr_dijkstra
db service      db/Dockerfile = postgis/postgis:17-3.6 + pgRouting (docker-compose, host port 5433); tables boundaries,
                osm_fetch, facilities (+ view facilities_latest), feature_fetch, buildings, roads, road_edges, road_nodes,
                master_plan (GeoMOLG master-plan offline fallback, loaded by scripts/load_master_plan.py),
                business_snapshots + business_points (association-analysis OSM snapshot, loaded by scripts/load_businesses.py),
                city_idw_baskets (IDW baskets + shuffle lifts of the big cities, scripts/build_city_rules.py)
                (don't switch to the pgrouting/pgrouting image: it has PostGIS 3.5 and cannot open the 3.6 data volume)
```
- Per-user state: `agent/session.py` (`Session`: study area, last distances, route points A/B set with the map's route
  button (`POST /api/route/points`), view = map layers/table/chart/citations, report, tool log).
- Raw OSM results are NOT given to the LLM (too many tokens); tools return short JSON summaries.
- Which source answers what (also in the system prompt, `DATA SOURCES`): OpenStreetMap for what is mapped
  (facilities, buildings, roads, routes); GeoMOLG for what OSM does not have (master-plan zone + that zone's building
  rules, Areas A/B/C, agricultural value, reserves, land cover, archaeological sites): `geomolg_at_point` /
  `geomolg_in_area` (features downloaded directly by `arcgis_server/geomolg.py`, measured per class by
  `geo/helpers.summarise_layer`); PCBS for statistics; documents for the text of rules. `built_up` switches to the
  GeoMOLG buildings by itself when OSM has no mapped buildings in the area or is unavailable (`building_source`).
- Docs search wrapper (`search_documents` in agent/tools.py) truncates passages for the LLM and stores full ones for the UI citations box.
- Every tool call is logged (`agent/tool_log.py`) and shown under «كيف حصلنا على هذه النتيجة؟», with WHY: every tool
  given to the model has an optional `reason` argument (`agent.with_reason`, carried in a ContextVar so parallel calls
  keep their own), and `agent/tool_reasons.py` has a fixed step name + reason in both languages for every logged step
  (a test checks it covers all of them). Add an entry there when you log a new step name.
- Saved results, shared by all users for 7 days (both cleared by `--clear-cache`, not in the seed):
  - `agent/answer_cache.py`: a small Groq call (`GROQ_CACHE_MODEL`, default gpt-oss-20b) turns the question into a
    fixed "meaning" JSON; code resolves places to PCBS codes and adds the map selection when the answer can depend on it;
    sha256 = key. Exact key + same `data_version` (CSV data, catalogue, system prompt, tools, `CACHE_VERSION`) = hit:
    no tools, no big model, «⚡ نتيجة محفوظة» + «إعادة الحساب» (`/api/ask` `refresh: true`). Errors, questions back to the
    user and failed steps (source_unavailable, need_*, no_route, …) are not saved. Bump `CACHE_VERSION` when tools or
    SQL change answers.
  - `agent/step_cache.py`: coverage_gap, built_up, buildings_near_road and fastest_route results by input hash
    (+ download dates); logged as `saved step: <name>`.
  - `SAVED_RESULTS=0` turns both off (the tests do this in conftest.py; cache tests switch it on).
- Every answer has its own printable report: `/api/ask` saves a snapshot (question, answer, view, tool log)
  and `backend/answer_report.py` renders it (`GET /api/report/answer/{id}`). `backend/report.py` = locality report.
- The answer report's narrative (title, summary, findings, what the map shows, ≤3 recommendations, data notes) is
  written by Groq in `backend/ai_report.py` (`REPORT_SYSTEM_PROMPT`): it gets the question, the answer, the
  report's map PNG and the tool results as JSON. Needs a vision model (`GROQ_REPORT_MODEL`, default
  `qwen/qwen3.8-27b`; gpt-oss cannot read images), falls back to `GROQ_MODEL` without the image, then to the
  data-only report. `check_numbers` removes every sentence with a number not in the inputs (golden rule 2).
  The text is kept per snapshot and language; `?refresh=true` rewrites it, `?ai=false` skips it.
  Groq's free tier allows ~8,000 tokens/min for this model: about two reports a minute.

## Run / test
Everything runs in Docker: `docker compose up --build` → http://localhost:8000 (API docs /docs).
Frontend dev: `cd frontend && npm run dev` → http://localhost:5173 (proxies /api to :8000). `npm run build` = type check.
`npm run lint` = Oxlint (React hooks rules; ESLint's TypeScript parser does not support TypeScript 7).
Frontend styles: Tailwind classes with logical sides (`ms-`/`pe-`/`start-`), colours and fonts only in `src/index.css`.
```
docker compose run --rm app pytest                          # offline tests (no key, no internet; PostGIS starts automatically)
docker compose run --rm app python -m scripts.check_servers  # PostGIS check, MCP tools, Groq models
docker compose run --rm app python -m scripts.download_documents  # download MoLG PDFs + build the index
docker compose run --rm app python -m geo.db [--clear-cache] # database status / clear cached OSM data
docker compose run --rm app python -m agent.cli "سؤال"        # CLI
docker compose run --rm app python -m scripts.run_eval       # 50 test questions -> tests/results.csv
docker compose run --rm app python -m docs_server.build_index
docker compose run --rm app python -m scripts.calibrate_docs # pick DOCS_MIN_SIMILARITY
docker compose run --rm app python -m pcbs_server.prepare_data
docker compose run --rm app python -m scripts.load_master_plan  # load cache/master_plan.gpkg -> master_plan (GeoMOLG offline fallback)
docker compose run --rm app python -m scripts.load_businesses    # import OSM category snapshot -> business_snapshots/business_points (Associations page)
docker compose run --rm app python -m scripts.build_city_rules   # rebuild the big-city IDW baskets + chance test (load_businesses runs it)
docker compose run --rm app python -m scripts.calibrate_associations  # real vs shuffled rule counts -> docs/association_calibration.csv
docker compose run --rm app python -m scripts.evaluate_associations --locality-key 301810 --target hairdressers  # west/east holdout audit
```
Local (no Docker) needs **Python 3.13** (osm-mcp-server requires it) and the database: `docker compose up -d db`
(`DATABASE_URL` in `.env`). Run scripts as modules from the repo root.
Tests use a fake LLM, fake OSM data and `EMBED_MODEL=fake` — keep new tests offline the same way.
Tests that need geometry take the `postgis` fixture (conftest.py); they are skipped if the database is not running.

## Data
- PCBS CSVs: `pcbs_server/data/` (headers fixed — see build prompt §8). `scripts/prepare_localities.py` builds
  `localities.csv` / `population.csv` (2017–2026 projections, 16 governorate tables on microdata.pcbs.gov.ps),
  `governorates.csv`, `enrolment.csv` and `geo/data/palestine_regions.geojson`; map points come from OSM places.
  Localities it could not place go to `localities_review.csv` (type lat/lon there and run it again; never invent
  points). `census_2017.csv` is still Ramallah & Al-Bireh only. Gaza figures are pre-war projections (the tools say so).
- Locality outlines: Nominatim first (only town/village outlines, `countrycodes=ps`, ≤ 150 km²), then
  `load_osm --outlines` takes named areas from the Geofabrik extract for the rest, ONLY when the main name matches,
  camp ↔ camp, and the name is not another locality's (list: `cache/localities/outlines_matched.csv`). About 2/3
  of localities have no outline in OSM: they keep the labelled 2 km circle (most villages are mapped as a point).
- Palestine outline: `geo/palestine.py` (`regions` table: 16 governorates + PS-WB / PS-GZ as their union);
  OSM downloads are clipped to it, so nothing comes from across the Green Line.
- Rules PDFs: `docs_server/documents/` + one row per PDF in `catalogue.csv`. Only catalogued PDFs are indexed.
  `scripts/download_documents.py` downloads the 5 MoLG regulations and fills `catalogue.csv`.
  `build_index.chars_text` rebuilds each PDF line from letter positions (fixes swapped ligatures like «األبنية» and
  numbers out of place in right-to-left lines); don't go back to `page.get_text("text")`. `table_rows` writes ruled
  tables (e.g. setbacks/ratios per zone, Table 2 of the 2011 regulation) one labelled row per line, and each
  row is its own passage (the agent cuts passages to 180 words, so long table passages lost rows).
  The documents are Arabic: the `search_documents` tool tells the model to search in Arabic (English queries score low).
  BM25 uses light Arabic stemming (`common/text.tokenize`). Bump `build_index.INDEX_VERSION` when any of this changes.
  Index lives in the `docs-index` Docker volume (`docs_server/index/`); rebuilt automatically on start when PDFs/catalogue change.
  `docs_server/index_report.csv` flags scanned pages (no OCR) and fixed reversed-Arabic lines.
- Caches live in PostGIS: OSM facilities (`osm_fetch` + `facilities`), locality polygons (`boundaries`).
  A saved download is reused for 7 days for any box it COVERS (`ST_Covers`); if OSM is unreachable, an older
  covering download is used (the tool log and the model's note give its date). `python -m scripts.load_osm`
  saves facilities and roads for all of Palestine from Geofabrik's daily "Israel and Palestine" extract
  (`geo/osm_extract.py`: one ~120 MB file in `cache/geofabrik/`, cut with the `osmium` tool from the Docker image;
  ~2 min), builds the national routing network, and buildings for Ramallah & Al-Bireh (`--buildings <governorate>`
  for another one before a demo). Don't go back to tiled Overpass downloads: slow, and busy servers cut answers
  short (it lost about half the schools). On-demand downloads in the app still use Overpass: osm-mcp-server gets
  406 (no User-Agent), so points usually come from geo/osm_fallback.py (several servers, OVERPASS_URLS; an answer
  with an error "remark" = cut short = treated as failed).
  Reset with `python -m geo.db --clear-cache`. Open them in QGIS (localhost:5433, palgis/palgis).
- GeoMOLG (https://geomolg.ps, Ministry of Local Government): ArcGIS Server 10.71 at
  `orthophotos.geomolg.ps/adaptor/rest/services` (GEOMOLG_URL); every service answers only with a token. With `GEOMOLG_USERNAME` + `GEOMOLG_PASSWORD`
  `geomolg.token()` logs in to `.../adaptor/tokens/generateToken` itself (1-hour token tied to `GEOMOLG_REFERER`,
  renewed before it ends and once more on ArcGIS error 498/499); else a ready `GEOMOLG_TOKEN` (expires, not renewed);
  else the PUBLIC token the open GeoMOLG viewer carries in its Geocortex site config (`GEOMOLG_PUBLIC_CONFIG_URL`,
  the A3 site `map?f=json`): no account needed, cached 1h, re-fetched on 498/499. Set `GEOMOLG_PUBLIC=0` to turn the
  public fallback off (the tests do, to stay offline). The public token is the portal's own — note it in a demo.
  Layers, field names and what each answers: `arcgis_server/layers.csv` (field names taken from the public GeoMOLG
  viewer configuration, not yet checked against the live service: `python -m scripts.check_servers` does that once a
  login is set). Without a login, a token or the public fallback every GeoMOLG step says "not available" and is never saved in the answer cache.
  Layers are in EPSG:28191; we ask for lon/lat (outSR=4326) and measure in EPSG:32636 like everything else.
  OFFLINE FALLBACK (GeoMOLG closes to the public in the mornings): a local snapshot of the master-plan land-use
  layer lives in the `master_plan` PostGIS table, loaded once from a GeoPackage by `scripts/load_master_plan.py`
  (`cache/master_plan.gpkg`, EPSG:28191, read with plain sqlite3 — no GDAL/GeoPandas). `arcgis_server/fallback.py`
  reads it, and `geomolg.features_in_box` / `at_point` use it ONLY after a live call fails (the online path is
  unchanged). Only the "landuse" layer has a snapshot; other layers still say "not available" when GeoMOLG is
  closed. The point fallback gives the zone but not its building rules (only the live service has those). The
  answer says «نسخة محلية محفوظة … / local master-plan snapshot».
- Embeddings: local `intfloat/multilingual-e5-base` (needs `passage: ` / `query: ` prefixes; handled in docs_server/embedder.py).

## Defaults
Health gap 1,000 m · schools 500 m · population = 2026 (latest year of the PCBS 2017–2026 locality projections) · fallback boundary = 2 km circle around PCBS centre (labelled approximate) · Groq model `openai/gpt-oss-120b`, fallback `openai/gpt-oss-20b`, temperature 0.

## Conventions
- User-facing text in Arabic (MSA) and English (`Session.language`, chosen in the UI; the model gets
  «Reply language»); code, comments, docstrings and the system prompt in English.
- MCP tool docstrings: English + one Arabic example (the LLM reads them to choose tools). Keep them short.
- PCBS tools return `{"status": "ok", "value", "unit", "year", "data_type", "geography", "source_title", "source_url"}` or `{"status": "not_available", "reason", "suggestion"}`.
- After changing code, run `pytest`. After changing prompts or tools, run `scripts.run_eval` (target: correct tool ≥ 85%). Fill `qgis_expected` in
  tests/test_questions.csv from QGIS (same area, measured in EPSG:32636) and compare it with the answers in results.csv.

## Ownership (ERD)
Student A: agent/, geo/, arcgis_server/ · Student B: pcbs_server/, docs_server/ · Student C: frontend/, backend/, report, tests/docs.
