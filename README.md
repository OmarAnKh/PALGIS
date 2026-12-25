# PalGIS Assistant

An AI assistant (Arabic and English) that gives spatial answers and one-page reports about Palestinian
localities in **all of Palestine** (West Bank and Gaza Strip, 463 PCBS localities in 16 governorates).

## Team

**Supervisor** **Dr.Ehab Hijazi** 

| Role | Name |
|---|---|
| Student | **Jaber Allawnah** |
| Student | **Omar Khalili** |
| Student | **Saleh Owes** |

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

Optional: official GeoMOLG layers (Areas A/B/C, master-plan zones…) need a Ministry of Local Government account in
`.env` ([setup guide](docs/setup_guide.md), step 5); without it those questions say "not available".

Run the tests: `docker compose run --rm app pytest`. Without Docker, or if something goes wrong:
[docs/setup_guide.md](docs/setup_guide.md).

## Documentation

| Document | For | What is in it |
|---|---|---|
| [User guide](docs/user_guide.md) | Planners, anyone using the app | The screen, choosing an area, what to ask, reading answers, reports, limits |
| [Spatial associations](docs/spatial_associations.md) | Students and analysts | Import business categories, discover rules, rank the best areas for a new business (site finder) |
| [Setup guide](docs/setup_guide.md) | Anyone installing it | Docker or local install, troubleshooting, QGIS, demo checklist |
| [System design](docs/system_design.md) | Team, reviewers, the committee | Goals, constraints, context, architecture, request flow, concepts, decisions, quality, risks, glossary |
| [Reference](docs/reference.md) | Developers (look things up) | The 20 tools, MCP servers, HTTP API, database tables, data files, settings, commands, defaults |
| [Developer guide](docs/developer_guide.md) | The team, future maintainers | Repository layout, project rules, workflow, tests and evaluation, how to add tools / documents / data |
| [Data sources](docs/data_sources.md) | Everyone | Every dataset: what, licence, date, limits; the indexed documents |
| [OSM tools](docs/osm_tools.md) | Developers | The ready-made OpenStreetMap MCP server and why we add a fallback |
| [Diagrams](docs/diagrams/) | Everyone | [Architecture (C4)](docs/diagrams/architecture.md), [sequence diagrams](docs/diagrams/sequence.md), [GeoMOLG](docs/diagrams/geomolg.md), images in `docs/diagrams/img/` |

All of the above in one file: [PalGIS_Documentation.pdf](docs/PalGIS_Documentation.pdf).

Other files: [CLAUDE.md](CLAUDE.md) (the team's working notes and rules), [demo_questions.txt](demo_questions.txt)
(the demo script), [tests/test_questions.csv](tests/test_questions.csv) (evaluation questions),
[ERD-01 PalGIS Assistant v0.3.pdf](ERD-01%20PalGIS%20Assistant%20v0.3.pdf) (requirements).

## How these documents are organized

- **By reader need**, following [Diátaxis](https://diataxis.fr/): the user guide and the how-to sections help people
  *do* things; the reference is for *looking up* exact facts; the system design *explains* how and why.
  Each fact lives in one place; other pages link to it.
- **The system design** follows a shortened [arc42](https://arc42.org/overview) template (12 sections, kept short).
- **The diagrams** use the [C4 model](https://c4model.com/): Level 1 System Context and Level 2 Containers, plus
  sequence diagrams for the runtime view. They are written in [Mermaid](https://mermaid.js.org/), so they live in the
  repository as text, GitHub draws them, and anyone can edit them.

Keep the docs true: when you change behaviour, update the one page that owns that fact in the same commit.

## Built with

Groq (`gpt-oss-120b`, fallback `gpt-oss-20b`) · LangChain · Model Context Protocol (4 servers) · FastAPI ·
PostgreSQL + PostGIS + pgRouting · ChromaDB + BM25 (document search) · React + TypeScript + Leaflet · Docker Compose.

Data credits: © OpenStreetMap contributors (ODbL) · Palestinian Central Bureau of Statistics · Ministry of Local
Government · GeoMOLG.
