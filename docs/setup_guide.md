# Setup guide

## A. With Docker (recommended)

1. Install Docker Desktop (Windows/Mac) or Docker Engine + compose plugin (Linux).
   On Windows, Docker Desktop must be running (whale icon in the tray).
2. In the project folder: copy `.env.example` to `.env` and put your Groq key in it.
3. `docker compose up --build` → open <http://localhost:8000> (API documentation at `/docs`).
   This starts the PostGIS database (`db`) and the app (`app`); the app waits until the database is ready.
4. Optional, once: download and index the regulation PDFs:
   `docker compose run --rm app python -m scripts.download_documents`
5. GeoMOLG access (official Ministry of Local Government layers: master-plan zones and their building
   rules, Areas A/B/C, agricultural value, reserves, land cover, archaeological sites). **It works out of the box:**
   with no account and no token the app uses the open GeoMOLG viewer's **public token** (`GEOMOLG_PUBLIC=1`, the
   default — it is the portal's own token, so note that in a demo). Only with `GEOMOLG_PUBLIC=0` and no account/token
   do these questions get "GeoMOLG is not available". For your own account from the Ministry that can
   create ArcGIS tokens (test it at <https://orthophotos.geomolg.ps/adaptor/tokens/>), put it in `.env`:
   ```
   GEOMOLG_USERNAME=...
   GEOMOLG_PASSWORD='...'      # single quotes if it contains $ or #
   ```
   The app logs in by itself and renews its 1-hour token. Instead of an account you can paste a ready token in
   `GEOMOLG_TOKEN` (made on that page with Client = HTTP Referer, Referer = `https://palgis.local`; leave the
   username and password empty, or they are used first). A ready token is not renewed: note its end date.
   Check it: `docker compose run --rm app python -m scripts.check_servers` (GEOMOLG section), then
   `docker compose up -d --force-recreate app` so the app reads the new `.env`.
6. Optional: GeoMOLG master-plan **offline snapshot**, so land-use (master-plan zone) answers keep working when
   GeoMOLG closes to the public in the mornings. Put the GeoPackage `cache/master_plan.gpkg` (obtain it from the
   team — it is git-ignored and not in the seed) in place, then load it once:
   `docker compose run --rm app python -m scripts.load_master_plan`. Only the land-use layer has a snapshot; the
   other GeoMOLG layers still need the live service.
7. Optional: the **Associations** page (spatial association rules and candidate areas). A fresh database has no
   business snapshot, so the page — and the `spatial_associations` chat tool — reply `data_required` until you
   import one, once:
   `docker compose run --rm app python -m scripts.load_businesses`. It reuses the Geofabrik OSM extract (downloads it
   if needed, a few minutes) and imports the 12 service / business categories. Run one importer at a time, and **not**
   at the same time as `scripts.load_osm` (they share osmium's intermediate files). The snapshot is reference data:
   it is not in the seed and `--clear-cache` does not remove it.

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
| GeoMOLG questions say "not available" | The public token is off (`GEOMOLG_PUBLIC=0`) with no account/token, or GeoMOLG is closed to the public and the layer has no offline snapshot. Check step 5; after an `.env` change run `docker compose up -d --force-recreate app` |
| A GeoMOLG land-use answer is marked «نسخة محلية محفوظة / local master-plan snapshot» | Normal: the live service was unavailable, so the answer came from the `master_plan` snapshot (step 6). It gives the zone but not its building rules |
| `check_servers`: "GeoMOLG login failed … Invalid credentials" (401) | The token service refuses the username/password. Test them at <https://orthophotos.geomolg.ps/adaptor/tokens/>: if they fail there too, ask the Ministry for an ArcGIS Server account that can generate tokens. If they work there, check `.env` (quotes around a password with `$` or `#`). After a failed login the app waits 5 minutes before trying again |
| `check_servers`: every GeoMOLG layer "not answering" with "Expecting value", or "Invalid Token" (498) | The ready token in `GEOMOLG_TOKEN` was refused: expired, or made for another Referer/IP. Make a new one (step 5) |
| Need to reset cached OSM data | `docker compose run --rm app python -m geo.db --clear-cache` (or delete everything, database included: `docker compose down -v`) |
| The Associations page says the business data must be imported (`data_required`) | No snapshot yet, or it is from an older category catalogue: run `docker compose run --rm app python -m scripts.load_businesses` (step 7) |
| `load_businesses` says an import is already running (lock file) | A previous import was interrupted. Confirm no importer is running, then remove `cache/geofabrik/business-import.lock` and run it again |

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
2. `scripts.check_servers` passes. If you use GeoMOLG with a ready token, make sure it is still valid on demo day
   (or use an account: its token renews itself).
3. The seeded database already has the OSM data. For buildings in another governorate run
   `docker compose run --rm app python -m scripts.load_osm --buildings <governorate>`. Then ask the demo questions
   once before presenting (`demo_questions.txt`): they are saved and come back instantly (⚡).
   To demo the **Associations** page, import the business snapshot first (step 7) — it is not in the seed.
4. Demo (build prompt §14): report on Ramallah with 1 km health gap → «غيّر المسافة إلى 800 متر» →
   «قارن مع البيرة» → «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟» → open the cited page → «📄 التقرير».
