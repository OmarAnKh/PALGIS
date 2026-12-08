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
| `port is already allocated` | another app uses 8000: change `"8000:8000"` to `"8080:8000"` in `docker-compose.yml` and open :8080. If it is port 5432 (a local PostgreSQL), change `"127.0.0.1:5432:5432"` to `"127.0.0.1:5433:5432"` |
| "PostGIS is not reachable" / «قاعدة البيانات المكانية غير متاحة» | the `db` container is not running: `docker compose up -d db`, then check with `docker compose run --rm app python -m geo.db` |
| Answer says GROQ_API_KEY is missing | create `.env` (not `.env.example`) and restart: `docker compose up` |
| "Groq rate limit" message | free tier limits per minute; wait a minute. The app retries 3 times, then switches once to the fallback model |
| Map is grey | the browser needs internet for map tiles and the Leaflet library |
| `osm: error` in "حالة الخوادم" | the OSM server could not start; other features still work. Run `scripts.check_servers` |
| OSM answers are slow the first time | public Overpass/Nominatim; results are cached in PostGIS for 7 days – run the demo questions once before the demo |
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
user `palgis`, password `palgis`. Add `boundaries` (locality polygons) and `facilities_latest`
(mapped facilities). Use QGIS's *Measure line* tool to check distances from the app (ERD N3).

## D. Testing a custom MCP server with MCP Inspector

```bash
npx @modelcontextprotocol/inspector python -m pcbs_server.server
npx @modelcontextprotocol/inspector python -m docs_server.server
```
(Run from the project folder, with the virtual environment active. Needs Node.js.)

## E. Demo checklist

1. Real data loaded (no yellow SAMPLE banner) – or say clearly that sample data are shown.
2. `scripts.check_servers` passes.
3. Save the OSM facilities and roads of all of Palestine (Geofabrik extract, a few minutes): `docker compose run --rm app python -m scripts.load_osm`
   (re-run until every type says "saved"; the public Overpass servers are often busy). Then ask the
   6 demo steps once before presenting.
4. Demo (build prompt §14): report on Ramallah with 1 km health gap → «غيّر المسافة إلى 800 متر» →
   «قارن مع البيرة» → «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟» → open the cited page → «📄 التقرير».
