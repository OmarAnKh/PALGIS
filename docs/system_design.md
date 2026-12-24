# PalGIS Assistant – System design

This document explains **how the system is built and why**. It follows a shortened
[arc42](https://arc42.org/overview) template; the diagrams use the [C4 model](https://c4model.com/).
Editable diagram sources: [`diagrams/architecture.md`](diagrams/architecture.md), [`diagrams/sequence.md`](diagrams/sequence.md),
[`diagrams/geomolg.md`](diagrams/geomolg.md).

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
| Spatial association rules and candidate areas (Apriori over mapped OSM categories) | «اكتشف الارتباطات المكانية بين المقاهي والصيدليات» · «اقترح مناطق مرشحة لصالون حلاقة» |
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
| GeoMOLG ArcGIS (Ministry of Local Government) | Official layers OSM does not have: master-plan zones and their building rules, Areas A/B/C, agricultural value, reserves, land cover, archaeological sites, MoLG buildings | On demand; every service needs a token — from a GeoMOLG account (`GEOMOLG_USERNAME` / `GEOMOLG_PASSWORD`; the app gets and renews it), a ready `GEOMOLG_TOKEN`, or the open viewer's public token (no account). The master-plan land use also has a local offline snapshot |
| OpenStreetMap (association snapshot) | 12 service / business categories for spatial association analysis (`business_snapshots` / `business_points`) | Imported once by `scripts.load_businesses`; separate from the on-demand OSM caches |

---

## 4. Solution strategy

| Problem | Approach |
|---|---|
| Understand free-form Arabic / English questions | An LLM **agent** (LangChain `create_agent` + Groq `gpt-oss-120b`) chooses among 20 tools |
| Correct numbers | The model never computes: tools run tested SQL in **PostGIS**, measured in EPSG:32636 (metres) |
| Find services / businesses that cluster together | **Apriori** association rules over an imported OSM category snapshot, with inverse-distance baskets in PostGIS; evidence of mapped co-occurrence only (not demand or profit) |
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
| Analysis tools | `agent/tools.py` | The 13 tools we wrote (study area, facilities, gap, route, spatial associations, …) | Student A |
| Association engine | `geo/association.py`, `geo/business_categories.py` | Spatial baskets in PostGIS + Apriori rules and candidate areas; snapshot imported by `scripts/load_businesses.py` | Student A |
| Saved results | `agent/answer_cache.py`, `agent/step_cache.py` | Answer cache by meaning, cache of heavy SQL steps | Student A |
| Tool log and reasons | `agent/tool_log.py`, `agent/tool_reasons.py` | Logs each step with its reason, in both languages | Student A |
| MCP hub | `agent/mcp_hub.py`, `mcp_servers.json` | Starts the 4 MCP servers once and keeps their sessions open | Student A |
| OSM data access | `agent/osm_data.py`, `agent/built_data.py` | Facilities, buildings and roads, saved in PostGIS | Student A |
| Spatial library | `geo/helpers.py`, `geo/routing.py`, `geo/palestine.py`, `geo/db.py` | Spatial SQL, routing, Palestine outline, tables | Student A |
| OSM downloads | `geo/osm_extract.py`, `geo/osm_fallback.py`, `scripts/load_osm.py` | Geofabrik extract (bulk), Overpass (on demand) | Student A |
| PCBS server | `pcbs_server/` | 6 MCP tools over the PCBS CSV files | Student B |
| Documents server | `docs_server/` | PDF indexing and hybrid search (3 MCP tools) | Student B |
| ArcGIS server | `arcgis_server/` | GeoMOLG client + layer catalogue (`layers.csv`), 2 MCP tools | Student A |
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

### 6.3 GeoMOLG layers

![GeoMOLG architecture](diagrams/img/geomolg_architecture.png)

![GeoMOLG sequence](diagrams/img/geomolg_sequence.png)

A point question (`geomolg_at_point`) goes through the arcgis MCP server, one small query per layer. An area question
(`geomolg_in_area`, and `built_up` when OSM has no buildings) downloads the features directly with
`arcgis_server/geomolg.py` (pages of 1,000, at most 20,000, kept in memory for 24 h); PostGIS clips them to the
study area and measures dunams and % per class. Every query carries a token. `geomolg.py` gets one in order: the
account in `.env` (logged in and renewed itself), a ready `GEOMOLG_TOKEN`, or — with no account and no token — the
public token that the open GeoMOLG viewer carries in its site configuration (`GEOMOLG_PUBLIC`, cached an hour,
re-fetched when a token is refused); so GeoMOLG works out of the box without an account. GeoMOLG closes to the
public on some mornings; when a live call then fails, the master-plan **land-use** layer is answered from a local
offline snapshot in the `master_plan` PostGIS table (`arcgis_server/fallback.py`, loaded once by
`scripts/load_master_plan.py`), marked «نسخة محلية محفوظة / local master-plan snapshot» (zone only, no building
rules); the other layers stay "not available" until the service reopens. Diagrams:
[`diagrams/geomolg.md`](diagrams/geomolg.md).

### 6.4 Failure behaviour

| Failure | What the user sees |
|---|---|
| Groq rate limit on the main model | ⏳ notice; the question is answered by the fallback model |
| Both models limited | ⚠️ "Groq usage limit reached, wait a minute" (in the user's language) |
| An MCP server does not start or answer in 20 s | That server is marked unavailable in the status panel; the rest works |
| OpenStreetMap unreachable | An older saved download is used and its date is given; otherwise a clear message |
| PostGIS down | Banner «قاعدة البيانات المكانية غير متاحة» / "The spatial database is not available" |
| GeoMOLG: no account/token and the public token is off, or every token is refused | "GeoMOLG is not available" with the reason (in the user's language); never saved as an answer; the rest works |
| GeoMOLG token expired or rotated during use | The app logs in again (or re-fetches the public token) and repeats the query once; the user sees nothing |
| GeoMOLG closed to the public (morning hours) | Land-use answers come from the local `master_plan` snapshot, marked «نسخة محلية محفوظة»; the other GeoMOLG layers say "not available" until it reopens |
| Place not found / ambiguous | The assistant asks which locality is meant |

### 6.5 Spatial associations (`POST /api/associations/analyze`)

![Associations analysis](diagrams/img/sequence_associations.png)

The Associations page — and the `spatial_associations` chat tool — use a separate engine (`geo/association.py`) with
no LLM and no Groq key. From one consistent PostGIS snapshot it makes each mapped business a **basket**: its own categories
weigh 1, every other category `min(1, 50 m / distance to its nearest point)`, 0 beyond the radius (250 / 500 /
1,000 m). **Weighted Apriori** mines itemsets of up to three categories (an itemset weighs as much as its lightest
member) and returns rules with weighted support, confidence and lift. The rules are mined from the stored baskets of
the **big West Bank cities** (PCBS 2026 population ≥ 40,000 with a real outline; `geo/city_rules.py`, table
`city_idw_baskets`) and only applied to the study area, so villages get results too. A rule is kept only if its lift
beats the same rule in all 20 shuffles of the city categories (`times_chance` = lift ÷ mean shuffled lift). With a
target category it also returns candidate points (sample points every 100 m where a rule matches and no target is
mapped within 100 m). Analyses are capped (≤ 250 km², 45 s) and are **never answer-cached** — a rule is evidence of mapped co-occurrence, not demand or profitability. The
imported snapshot (`business_snapshots` / `business_points`) is separate from the on-demand OSM caches and is not
cleared by `--clear-cache`. Method, denominator and evaluation: [spatial_associations.md](spatial_associations.md).

### 6.6 Site finder (`site_finder` tool, `POST /api/site/rerank`)

A decision-support step on top of 6.5 for «where should I open a café?». `site_finder` runs the association analysis
with the business as target (500 m radius, retried at 1,000 m when 500 m gives no rule for it). A sample point is
**eligible** only if a rule for the business matches it and the business is not mapped within 100 m.
`geo/site_selection.py` measures each eligible point in PostGIS (distance to the nearest mapped competitor and main
road; building footprint share and master-plan zone share in a 100 m circle — streets left out) and scores it 0–100 as
a weighted sum of five criteria (rules = strength of the best matching rule, competition, roads, zoning, buildings). Weights start from a
preset per business type; a criterion with no data for the area is dropped and its weight shared among the others
(said in the answer). The top 10 points at least 500 m apart are listed with a High / Medium / Low evidence
label. The sliders under the answer call `/api/site/rerank`, which re-ranks with the same pure function (no database,
no LLM) and updates the answer's report. Population is shown as context, not scored (one figure for the whole
locality). Decisions: [site_selection_plan.md](site_selection_plan.md).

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

`SAVED_RESULTS=0` turns the two result caches off. `python -m geo.db --clear-cache` empties them. Spatial association
analyses (§6.5) are **not** answer-cached: they always recompute from the current imported snapshot.

### 8.8 Privacy and security
- No user accounts. Each browser gets a random session id (`X-Session-Id`); conversations live in memory and are
  forgotten after 12 hours unused.
- Sent to Groq: the question, the last 4 questions and answers, short tool summaries, and (for reports) the map image.
  No personal data is needed to use the system.
- GeoMOLG: the account (`GEOMOLG_USERNAME` / `GEOMOLG_PASSWORD`) or token lives only in `.env`. The password is
  sent only to the GeoMOLG token service (HTTPS POST, never in a URL), never to Groq, and never appears in an answer
  or the tool log. After a refused login the app waits 5 minutes so the account is not locked.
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
| D13 | Choose the source by question type: OSM for what is mapped, GeoMOLG for official planning layers; `built_up` falls back to GeoMOLG buildings in code | Let the model pick freely between two building sources | The professor's rule (OSM when it can answer, otherwise GeoMOLG); a fixed rule in code is predictable and testable |
| D14 | GeoMOLG access by account: the app gets a 1-hour token itself and renews it (2026-12-10) | A ready token pasted in `.env` (still supported) | Tokens expire (default 20 min, at most a year) and a dead token on demo day breaks every GeoMOLG answer; an account renews itself |
| D15 | Public-token fallback: with no account, use the token the open GeoMOLG viewer carries in its site config (2026-12-13) | Require an account for any GeoMOLG answer | The account we were given is refused; the public token lets GeoMOLG work out of the box. It is the portal's own token (note it in a demo) and self-heals when rotated |
| D16 | Offline master-plan snapshot in PostGIS, read only when a live call fails (2026-12-14) | Only live GeoMOLG | GeoMOLG closes to the public most mornings; a local snapshot keeps land-use answers working. Loaded from a GeoPackage with plain `sqlite3` (no GDAL/GeoPandas, golden rule 3); only the land-use layer has a snapshot |
| D17 | Spatial association analysis as a separate engine — Apriori over an imported OSM category snapshot, outside the LLM agent and the answer cache (2026-12-17) | Let the agent compute it per question; store it in the shared caches | It needs many mapped points over a grid, one repeatable snapshot and heavy SQL — unsuited to a per-question agent call, and the page runs with no Groq key. Results are evidence of mapped co-occurrence only (never demand, profit or a ranked site), so they are not answer-cached and the snapshot is kept separate from the request caches |
| D12 | Overpass fallback next to `osm-mcp-server` | MCP server only | Its `search_category` drops features mapped as areas and gets HTTP 406 (no User-Agent); see [osm_tools.md](osm_tools.md) |

---

## 10. Quality and evaluation

| Check | How | Result |
|---|---|---|
| Unit tests | `pytest`: fake LLM, fake OSM, fake embeddings, real PostGIS | 136 tests, all passing (offline) |
| Tool choice | `scripts/run_eval.py`: 50 questions in 12 categories (`tests/test_questions.csv`) | 42/45 (93%) on the pre-GeoMOLG set; GeoMOLG and association questions added since — re-run `run_eval`; target ≥ 85% |
| Associations | `scripts/evaluate_associations.py`: west / east holdout, precision and recall vs a category-richness baseline | Exploratory; a single split is diagnostic, not proof — see [spatial_associations.md](spatial_associations.md) |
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
| "Best place to build" | Based only on distance to existing facilities (coverage gap); no land use, slope, price or ownership | Stated in the answer; combine with GeoMOLG zones (`geomolg_in_area`) and population density later |
| Spatial associations | Rules are mapped OSM co-occurrence, not demand, profitability or premises availability; sensitive to the radius and to dense city centres (hence the chance test); download time is not the survey date; hairdressers include salons | Stated on the Associations page and in the tool note; a candidate is an area to investigate; validate in the field (see [spatial_associations.md](spatial_associations.md)) |
| Site finder | The ranking adds roads, zoning, buildings and competitors to the rules, but still has no demand, footfall, rent, premises or profit data; weights are presets, not calibrated; buildings exist only where loaded (Ramallah & Al-Bireh, Nablus); zoning is West Bank only; labels are a first proposal | Stated in the answer, the panel and the report; the user can change the weights; dropped criteria are named; an area is something to visit, not a site to sign for. The answer-cache meaning has no business-type field («open a café» and «open a bakery» could share a key); harmless while site answers are never saved |
| Routing | Estimated times, no traffic, one-way streets and checkpoints ignored, Gaza ↔ West Bank refused | Stated in every route answer |
| GeoMOLG layers | The ArcGIS services need a token. The account we were given is still refused (401 "Invalid credentials"), so the app runs on the **public viewer token** instead (no account; it is the portal's own). GeoMOLG also closes to the public most mornings — only the master-plan land-use layer then falls back to the local `master_plan` snapshot; the other layers say "not available". Field names in `layers.csv` come from the public viewer configuration; West Bank only | Ask the Ministry for a working ArcGIS Server account (then `GEOMOLG_USERNAME`/`PASSWORD` + `scripts.check_servers`); add a snapshot of more layers if needed |
| Groq free tier | About 10–20 new questions per day per model at heavy use | Saved results; shorter prompt; paid tier |
| Temperature 0 | Reduces but does not remove variation in wording | Saved results give identical repeat answers |
| Sessions in memory | Lost on restart; single server | Fine for a local demo |

---

## 12. Glossary

| Term | Meaning |
|---|---|
| Agent | The LLM plus the tools it can call in a loop until it can answer |
| Apriori | A classic algorithm that finds sets of items that often occur together, then association rules between them |
| Association rule | "An area with A (and B) tends to also have C", measured by support, confidence and lift |
| Basket (IDW) | One mapped business with a weight 0–1 per category nearby (1 within 50 m, falling with distance, 0 beyond the radius) — the unit of the association analysis |
| Coverage gap | Part of a study area farther than a set straight-line distance from every mapped facility |
| Dunam (دونم) | 1,000 m² |
| EPSG:4326 / EPSG:32636 | Longitude/latitude (storage, display) / UTM zone 36N in metres (measurement) |
| Locality (تجمع) | A PCBS statistical locality: city, town, village or refugee camp |
| MCP | Model Context Protocol: a standard way to expose tools to an LLM application |
| PCBS code | The Palestinian Central Bureau of Statistics identifier of a locality |
| pgRouting | PostgreSQL extension for shortest / fastest path on a road network |
| RAG | Retrieval-augmented generation: search documents, then answer from the passages found |
| RRF | Reciprocal-rank fusion: merges the vector and keyword search rankings |
| Support / confidence / lift | Weighted: support = summed itemset weight ÷ all baskets; confidence = weight of the whole rule ÷ weight of the antecedent; lift = confidence ÷ the consequent's overall frequency (> 1 = more than chance) |
| Study area (منطقة الدراسة) | The area an analysis runs on: a locality, a clicked point with a radius, or a drawn polygon |
| Saved result (⚡) | An answer reused from the answer cache instead of running the tools again |
