# PalGIS Assistant – Documentation

| Document | For | What is in it |
|---|---|---|
| [User guide](docs/user_guide.md) | Planners, anyone using the app | The screen, choosing an area, what to ask, reading answers, reports, limits |
| [Setup guide](docs/setup_guide.md) | Anyone installing it | Docker or local install, troubleshooting, QGIS, demo checklist |
| [System design](docs/system_design.md) | Team, reviewers, the committee | Goals, constraints, context, architecture, request flow, concepts, decisions, quality, risks, glossary |
| [Reference](docs/reference.md) | Developers (look things up) | The 18 tools, MCP servers, HTTP API, database tables, data files, settings, commands, defaults |
| [Developer guide](docs/developer_guide.md) | The team, future maintainers | Repository layout, project rules, workflow, tests and evaluation, how to add tools / documents / data |
| [Data sources](docs/data_sources.md) | Everyone | Every dataset: what, licence, date, limits; the indexed documents |
| [OSM tools](docs/osm_tools.md) | Developers | The ready-made OpenStreetMap MCP server and why we add a fallback |
| [Diagrams](docs/diagrams/) | Everyone | [Architecture (C4)](docs/diagrams/architecture.md), [sequence diagrams](docs/diagrams/sequence.md), images in `docs/diagrams/img/` |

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
