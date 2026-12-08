# PalGIS Assistant

An AI assistant (Arabic and English) that gives spatial answers and one-page reports about Palestinian
localities in **all of Palestine** (West Bank and Gaza Strip, 463 PCBS localities in 16 governorates).

> **Value:** planners get an evidence-backed answer to a planning question in minutes, without GIS
> expertise. Every figure is traceable to its source, and every step shows why it was needed.

Ask in Arabic or English, e.g. «أعطني تقريراً عن رام الله، وحدد المناطق التي تبعد أكثر من كيلومتر عن أقرب مركز صحي»
or "Fastest route from Nablus to Ramallah". You get a short answer, an interactive map, a table or chart, the
sources, the steps taken with their reasons, and a printable report. A question asked again (or with the same
meaning) within 7 days gets the saved result at once, marked ⚡, with a «إعادة الحساب» (Recompute) button.

![Containers](docs/diagrams/img/architecture_containers.png)

## Quick start

You need **Docker Desktop** (Windows / Mac) or Docker Engine (Linux), and a free **Groq API key**
from <https://console.groq.com/keys>.

```bash
cp .env.example .env            # Windows PowerShell:  copy .env.example .env
#   then put your key in .env:  GROQ_API_KEY=gsk_...
docker compose up --build
```

Open **<http://localhost:8000>** (API documentation: <http://localhost:8000/docs>). The first build downloads
~2.5 GB of packages (5–15 min); after that, start-up takes seconds. The database comes pre-loaded with OpenStreetMap
data for all of Palestine, so maps, counts and routes work without downloading anything.

Run the tests: `docker compose run --rm app pytest`. Without Docker, or if something goes wrong:
[docs/setup_guide.md](docs/setup_guide.md).

## Documentation

| I want to … | Read |
|---|---|
| Use the app | [User guide](docs/user_guide.md) |
| Install and run it | [Setup guide](docs/setup_guide.md) |
| Understand how it works and why | [System design](docs/system_design.md) (architecture, request flow, decisions, quality, limits) |
| Look up a tool, endpoint, table, setting or command | [Reference](docs/reference.md) |
| Change the code, add data, run the evaluation | [Developer guide](docs/developer_guide.md) |
| Know where the data comes from | [Data sources](docs/data_sources.md) |
| See the diagrams | [Architecture](docs/diagrams/architecture.md) · [Sequence](docs/diagrams/sequence.md) |

Start at [docs/README.md](docs/README.md) for the full list.

## Built with

Groq (`gpt-oss-120b`, fallback `gpt-oss-20b`) · LangChain · Model Context Protocol (4 servers) · FastAPI ·
PostgreSQL + PostGIS + pgRouting · ChromaDB + BM25 (document search) · React + TypeScript + Leaflet · Docker Compose.

## Team

| Area | Owner |
|---|---|
| `agent/`, `geo/`, `arcgis_server/`, `db/` | Student A |
| `pcbs_server/`, `docs_server/` | Student B |
| `frontend/`, `backend/`, reports, tests and docs | Student C |

Data credits: © OpenStreetMap contributors (ODbL) · Palestinian Central Bureau of Statistics · Ministry of Local
Government · GeoMOLG.
