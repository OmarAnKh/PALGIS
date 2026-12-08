# PalGIS Assistant

An AI assistant (Arabic and English) that gives spatial answers and short reports about Palestinian
localities in **all of Palestine** (West Bank and Gaza Strip, ~460 PCBS localities).
Each answer shows the steps taken and **why** each was needed; a question asked again (or with the same
meaning) within 7 days gets the saved result at once, marked ⚡, with a «إعادة الحساب» (recompute) button.

> **Value:** users get an evidence-backed answer to a planning question in minutes, without GIS
> expertise. Every figure is traceable to its source.

Ask in Arabic or English, e.g. «أعطني تقريراً عن رام الله، وحدد المناطق التي تبعد أكثر من كيلومتر عن أقرب مركز صحي»
or "Give me a report on Ramallah and show the areas more than 1 km from the nearest health centre", and get a
short answer, an interactive map, a table, a chart and (on request) a one-page report. The **English / العربية**
button switches the whole interface (and the answers and report) between the two languages.

---

## Run it (one command)

You need **Docker Desktop** (Windows/Mac) or Docker Engine (Linux), and a free **Groq API key**
from <https://console.groq.com/keys>.

```bash
# 1. once: create your settings file and paste your key into it
cp .env.example .env            # Windows PowerShell:  copy .env.example .env
#    then edit .env:  GROQ_API_KEY=gsk_...

# 2. every time
docker compose up --build
```

Open **<http://localhost:8000>** (API documentation: <http://localhost:8000/docs>).

**Ready on first start:** the database image (`db/Dockerfile`) includes saved OpenStreetMap data: facilities and
roads for all of Palestine, the governorate outlines, locality boundaries, and buildings for Ramallah & Al-Bireh (`db/seed/`). It is loaded automatically the first time
the database starts with an empty volume, so maps, counts and routes work without downloading anything.
Already ran an older version? Your old database volume is kept (the saved data is not loaded into it). To get it,
either run `docker compose run --rm app python -m scripts.load_osm` (downloads from OpenStreetMap), or start the
database from scratch with `docker compose down -v` then `docker compose up --build` (**deletes your local
database**, which only holds downloaded map data).
Stop with `Ctrl+C` (or `docker compose down`).

This starts two containers: **`db`** (PostgreSQL + PostGIS + pgRouting, does all the geometry and the fastest
routes, and stores locality boundaries and OSM data; built from `db/Dockerfile`) and **`app`** (FastAPI backend + the built React app + agent + MCP servers).
The first build downloads ~2.5 GB of Python packages (5–15 min). After that, start-up takes seconds.
The embedding model for document search (~1 GB) downloads automatically the first time you add PDFs.

Other commands (all run inside the container):

| What | Command |
|---|---|
| Check PostGIS, servers, tools and Groq models (Phase 1) | `docker compose run --rm app python -m scripts.check_servers` |
| Download the 5 MoLG regulation PDFs and index them | `docker compose run --rm app python -m scripts.download_documents` |
| Check the database / clear cached OSM data | `docker compose run --rm app python -m geo.db` (add `--clear-cache`) |
| Save OSM facilities and roads for all of Palestine + Ramallah/Al-Bireh buildings from the Geofabrik extract (~2 min + routing network; `--buildings <governorate>` for another one) | `docker compose run --rm app python -m scripts.load_osm` |
| Run all unit tests | `docker compose run --rm app pytest` |
| Ask from the command line | `docker compose run --rm app python -m agent.cli "كم عدد الصيدليات في البيرة؟"` |
| Run the 33 test questions → `tests/results.csv` | `docker compose run --rm app python -m scripts.run_eval` |
| Compare the two Groq models | `... python -m scripts.run_eval --model openai/gpt-oss-20b` |
| Convert PCBS Excel → CSV | `docker compose run --rm app python -m pcbs_server.prepare_data` |
| Rebuild the document index | `docker compose run --rm app python -m docs_server.build_index` |
| Choose the "no match" threshold | `docker compose run --rm app python -m scripts.calibrate_docs` |

Your project folder is mounted into the container, so edits to code, CSVs or PDFs are picked up
without rebuilding (restart with `docker compose restart` after changing data).

**See the data in QGIS:** *Layer → Add Layer → Add PostGIS Layers*, new connection: host `localhost`,
port `5433`, database `palgis`, user `palgis`, password `palgis`. Tables: `boundaries` (locality polygons),
`facilities_latest` (mapped facilities), `buildings`, `roads`, `road_edges` (the road network used for routes).
Useful for the distance check (ERD N3).

Running without Docker: see [docs/setup_guide.md](docs/setup_guide.md).

---

## What is inside

```
React app (frontend/, Arabic RTL / English LTR) ── chat · Leaflet map + drawing · table · chart · report
        │  JSON over HTTP (/api/...)
FastAPI backend (backend/) ── one conversation per browser · report HTML
        │
Agent (agent/) ── Groq LLM (langchain-groq) + LangChain agent + MCP client (langchain-mcp-adapters)
        │              │                     │                    │
 OSM MCP server   ArcGIS REST MCP server   PCBS MCP server     Docs MCP server
 (existing,       (small custom,           (custom,            (custom, RAG:
  osm-mcp-server)  GeoMOLG, optional)       pcbs_server/)       docs_server/)
        │              │                     │                    │
 Nominatim /      GeoMOLG ArcGIS          cleaned CSV files    ChromaDB + BM25 index
 Overpass         services                (PCBS tables)        of rules PDFs
+ geo/helpers.py ──► PostgreSQL + PostGIS (all geometry in SQL; metres via EPSG:32636;
                     pgRouting for the fastest route; stores locality boundaries and OSM data)
```

| Folder | Owner (ERD) | What it does |
|---|---|---|
| `pcbs_server/` | Student B | PCBS MCP server (6 tools), CSV data, `prepare_data.py` |
| `docs_server/` | Student B | Docs MCP server (3 tools), `build_index.py`, `documents/` |
| `arcgis_server/` | Student A | Small read-only ArcGIS REST MCP server for GeoMOLG land use |
| `agent/` | Student A | MCP hub, agent, analysis tools, prompt, cache, tool log, CLI |
| `geo/` | Student A | Geometry helpers (PostGIS SQL), database connection (`db.py`), Overpass fallback |
| `backend/` | Student C | FastAPI API (`main.py`), sessions, report HTML (`report.py`) |
| `frontend/` | Student C | React + TypeScript app (Vite): chat, map, tables, charts, report and documents pages, `src/i18n/` (all texts in Arabic and English) |
| `scripts/` | All | Server check, evaluation, calibration, start script |
| `tests/` | All | 33 test questions (fill `qgis_expected` from QGIS); `results.csv` is written by `run_eval` |

How one question flows: the React app sends the question and the chosen language to `POST /api/ask` →
the agent sends it with the current study area and the tool list to the Groq model → the model calls tools
(max 6) → tools fetch data from the MCP servers and do the maths in PostGIS through `geo/helpers.py` → the model
writes a short answer (Arabic or English) using only the returned numbers → the backend returns the answer plus
language-neutral map/table/chart data, and the app draws them with labels in the chosen language. Expand
**«كيف حصلنا على هذه النتيجة؟» / "How did we get this result?"** under any answer to see every tool call.

### Working on the frontend
Run the backend in Docker (`docker compose up`), then in another terminal:
```bash
cd frontend
npm install        # once
npm run dev        # http://localhost:5173 – reloads as you edit; /api is forwarded to the backend on :8000
```
`npm run build` checks the TypeScript and builds `frontend/dist` (the Docker image does this itself).
`npm run lint` checks the code with Oxlint.

---

## Configure

**`.env`** (never commit it; it is git-ignored)

| Setting | Meaning |
|---|---|
| `GROQ_API_KEY` | your Groq key |
| `GROQ_MODEL` / `GROQ_FALLBACK_MODEL` | default `openai/gpt-oss-120b` / `openai/gpt-oss-20b`. Groq retires models; `check_servers` tells you if one is gone |
| `GROQ_REPORT_MODEL` | default `qwen/qwen3.8-27b`: writes the answer reports and reads the map image, so it must accept images (`gpt-oss` models do not). If it fails, `GROQ_MODEL` writes the report without the image; if that fails too, the report shows the data only |
| `EMBED_MODEL` | `intfloat/multilingual-e5-base` (default) or `BAAI/bge-m3` |
| `DOCS_MIN_SIMILARITY` | document "no match" threshold (calibrate with `scripts.calibrate_docs`) |

**`mcp_servers.json`** – how each MCP server is started. Set `"enabled": false` to switch one off
(e.g. to demo the "OSM unavailable" case). Put the GeoMOLG land-use layer URL in
`arcgis.env.GEOMOLG_LANDUSE_URL` once you have confirmed it is publicly queryable
(format: `https://…/arcgis/rest/services/…/MapServer/0`). While it is empty, land-use questions answer
"not available".

---

## Load the real data

### PCBS (replaces the SAMPLE rows)
The repository ships **SAMPLE rows** (marked `SAMPLE — replace with official PCBS figures`) so the app
runs before real data arrive. While any are loaded, the app shows a yellow warning banner and the
model is told to say the figures are sample data.

1. Edit `pcbs_server/data/localities.csv` by hand: real PCBS codes, names, governorate, centre
   lat/lon, and spelling variants in `alt_names` (separated by `|`).
2. Save the downloaded PCBS Excel tables in `pcbs_server/raw/`.
3. Open `pcbs_server/prepare_data.py`, edit the SETTINGS block (file, sheet, column names).
4. Run `docker compose run --rm app python -m pcbs_server.prepare_data`, check the CSVs, restart.

To add another locality later, add rows to the CSVs – no code changes.

### Rules and instructions PDFs (RAG)
The five Ministry of Local Government regulations used by the test questions D1–D6 are downloaded,
catalogued and indexed with one command:
`docker compose run --rm app python -m scripts.download_documents`
(list of documents at the top of `scripts/download_documents.py`; source <https://www.molg.pna.ps/ar/categories/73/>).

To add other PDFs by hand:
1. Put the PDFs in `docs_server/documents/`.
2. Add one row per PDF to `docs_server/documents/catalogue.csv`
   (`doc_type`: regulation | instruction | master_plan | guideline; `municipality`: `national` or a name).
3. Restart (`docker compose restart`). The index is rebuilt automatically when files change.
4. Check `docs_server/index_report.csv`: scanned pages (no text) are flagged – they are **not**
   OCR'd. Reversed Arabic lines that were fixed are counted.
5. Run `scripts.calibrate_docs` and set `DOCS_MIN_SIMILARITY` in `.env`.

---

## Known limitations and next steps

- **OSM completeness:** facilities are "mapped facilities"; OSM may miss some. Answers say so.
- **Locality boundaries:** taken from Nominatim; if none is found, a 2 km circle around the PCBS centre
  is used and labelled *approximate* everywhere it appears.
- **Distances are straight-line** (no road network, by design).
- **OSM MCP server gap:** its `search_category` drops features mapped as areas; `geo/osm_fallback.py`
  adds them (see `docs/osm_tools.md`).
- **ArcGIS server:** no established open-source ArcGIS REST MCP server was found, so a ~80-line custom
  read-only one is included. GeoMOLG public access is still unconfirmed.
- **Not yet done (MAY items):** PDF export (use the browser's *Print → Save as PDF* on the report),
  automatic land-use → rules link, OCR.
- `tests/results.csv` is produced when the team runs `scripts.run_eval` with a Groq key; the
  numbers must then be checked by hand against PCBS tables and QGIS/Google Maps.

Next steps: real PCBS data and PDFs → calibrate threshold → run the evaluation with both models →
choose the default model → rehearse the demo (Section 14 of the build prompt) with a warm cache.

Data credits: © OpenStreetMap contributors (ODbL) · Palestinian Central Bureau of Statistics · GeoMOLG.
