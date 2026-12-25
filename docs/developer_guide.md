# PalGIS Assistant – Developer guide

For the team and anyone changing the code. Install first: [setup_guide.md](setup_guide.md).
How the parts fit together: [system_design.md](system_design.md). Exact names and values: [reference.md](reference.md).

## 1. Repository layout

```
agent/          the agent, our 13 analysis tools, saved results, tool log + reasons, MCP hub   (Student A)
geo/            PostGIS helpers, routing, Palestine outline, OSM downloads, association engine,
                database tables                                                                 (Student A)
arcgis_server/  GeoMOLG client + layer catalogue (layers.csv) + small MCP server               (Student A)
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

- **Unit tests** (136): `pytest` from the project root. They are offline: a fake LLM, fake OSM data and
  `EMBED_MODEL=fake`. Tests that need geometry take the `postgis` fixture (`conftest.py`) and are skipped if the
  database is not running. `conftest.py` sets `SAVED_RESULTS=0`; cache tests switch it on themselves.
- **Evaluation**: `scripts/run_eval.py` asks the 50 questions in `tests/test_questions.csv` with the real model
  and writes `tests/results.csv` (tools called, answer, time, whether the expected tool was used).
  Target: expected tool used in ≥ 85%; 42/45 before the GeoMOLG tools (G1–G3 and the association questions AS1–AS2
  added, Q23 changed): re-run. It empties the answer cache first so every question is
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

### Add or check a GeoMOLG layer
GeoMOLG layers are the rows of `arcgis_server/layers.csv` (service, layer id, geometry, the field with the class,
the fields shown at a point). Add a row, add its key to `GeomolgLayer` (and `GeomolgPointLayer` if it has point
fields) in `agent/tools.py`, a `geomolg_<key>` row in `pcbs_server/data/layer_catalogue.csv`, then run
`python -m scripts.check_servers`: with access set it downloads every layer around central Ramallah and prints the
classes, so a wrong field name shows as "(no value)". Only official layers that OSM does not have; parcels,
checkpoints and settlements are out of scope (CLAUDE.md rule 7).
Access (`arcgis_server/geomolg.py`): `token()` logs in to `.../adaptor/tokens/generateToken` with
`GEOMOLG_USERNAME` / `GEOMOLG_PASSWORD` (POST, 1-hour token tied to `GEOMOLG_REFERER`), renews it 5 minutes before
it ends and once more when ArcGIS answers 498/499; a failed login is not retried for 5 minutes. Tests never call the
real server: `agent/tests/test_geomolg.py` uses a fake ArcGIS server and a fake token service.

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
Rename the outputs to the names the pages use: `architecture-1/2` → `architecture_context` / `architecture_containers`,
`sequence-1/2/3/4` → `sequence_ask` / `sequence_report` / `sequence_associations` / `sequence_site_finder`, `geomolg-1/2` → `geomolg_architecture` / `geomolg_sequence`
(PNG and SVG). Run one `mmdc` at a time: two at once can fail to start Chrome.
Keep Arabic out of the diagram labels: the image renderer draws mixed Arabic / English in the wrong order.

## 6. Troubleshooting (development)

| Problem | Cause / fix |
|---|---|
| Tests skipped "PostGIS not running" | `docker compose up -d db` |
| Answers come back instantly with ⚡ while testing a change | Saved answers: use Recompute, `SAVED_RESULTS=0`, or `python -m geo.db --clear-cache` |
| "Groq usage limit" all the time | The free daily token quota is used up (200,000 tokens per model); wait, or test with saved answers |
| A route says "network being prepared" | The routing network is built in the background after start (~20 s) |
| An MCP server shows "Error" | `python -m scripts.check_servers`; switch one off with `DISABLE_SERVERS` |
| GeoMOLG says "not available" in tests or locally | Tests always run without GeoMOLG access (conftest.py empties the login and token); locally see [setup_guide.md](setup_guide.md) step 5 and its troubleshooting rows |
| Old data after pulling a new seed | The seed loads only into an empty volume: run `scripts.load_osm`, or `docker compose down -v` (**deletes the local database**) |

More start-up problems: [setup_guide.md](setup_guide.md#a-with-docker-recommended).
