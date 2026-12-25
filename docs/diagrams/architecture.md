# PalGIS Assistant – Architecture

Two levels of the [C4 model](https://c4model.com/): **System Context** (who uses the system and which outside
systems it depends on) and **Containers** (the deployable parts and how they talk).
Diagrams are [Mermaid](https://mermaid.js.org/): GitHub and VS Code draw them; edit the text to change them.
Exported images (PNG, made with mermaid-cli): `docs/diagrams/img/`.

## Level 1 – System Context

![System context](img/architecture_context.png)

```mermaid
flowchart TB
    user["<b>Municipal planner / decision maker</b><br/>[Person]<br/><small>Asks in Arabic or English.<br/>No GIS skills needed.</small>"]
    palgis["<b>PalGIS Assistant</b><br/>[Software system]<br/><small>Bilingual AI assistant: spatial answers, maps,<br/>reports and spatial association analysis<br/>for all Palestinian localities</small>"]

    groq["<b>Groq API</b><br/>[External system]<br/><small>LLM inference: gpt-oss-120b, gpt-oss-20b,<br/>qwen vision model (reports)</small>"]
    osm["<b>OpenStreetMap</b><br/>[External system]<br/><small>Geofabrik daily extract (bulk load),<br/>Overpass + Nominatim (on demand)</small>"]
    pcbs["<b>PCBS</b><br/>[External data source]<br/><small>Population 2017–2026, census 2017,<br/>enrolment (loaded once as CSV)</small>"]
    molg["<b>Ministry of Local Government</b><br/>[External data source]<br/><small>Building regulations<br/>(PDFs, downloaded once and indexed)</small>"]
    geomolg["<b>GeoMOLG ArcGIS</b><br/>[External system]<br/><small>Official MoLG layers: zones + building rules,<br/>Areas A/B/C, land value, sites (account or public token;<br/>land use also from a local snapshot)</small>"]

    user -- "Asks questions, selects areas on the map<br/>[HTTP, browser]" --> palgis
    palgis -- "Answers, maps, tables, steps + reasons, reports" --> user
    palgis -- "Prompts + tool schemas<br/>[HTTPS]" --> groq
    palgis -- "Facilities, roads, buildings,<br/>outlines, place names" --> osm
    palgis -. "Tables loaded once" .-> pcbs
    palgis -. "PDFs loaded once" .-> molg
    palgis -. "Official planning layers" .-> geomolg

    classDef system fill:#1168bd,stroke:#0b4884,color:#fff
    classDef external fill:#8a8a8a,stroke:#6b6b6b,color:#fff
    classDef person fill:#08427b,stroke:#052e56,color:#fff
    class palgis system
    class groq,osm,pcbs,molg,geomolg external
    class user person
```

Solid arrows = used while answering; dotted = loaded beforehand, or optional.

## Level 2 – Containers

![Containers](img/architecture_containers.png)

```mermaid
flowchart LR
    user["<b>User</b><br/>[Person]"]

    subgraph browser["Browser"]
        fe["<b>Web app</b><br/>[React + TypeScript SPA]<br/><small>Chat, Leaflet map + drawing, tables,<br/>charts. Arabic RTL / English LTR.<br/>Built files served by FastAPI.</small>"]
    end

    subgraph app["Docker container: app (Python 3.13)"]
        api["<b>Backend API</b><br/>[FastAPI]<br/><small>Sessions, /api/ask, /api/area/*,<br/>/api/associations/*, /api/site/rerank,<br/>/api/report/*, report pages</small>"]
        agent["<b>Agent</b><br/>[LangChain + Groq]<br/><small>Picks tools (max 6 calls),<br/>writes the answer. Logs each<br/>step with its reason.</small>"]
        cache["<b>Saved results</b><br/>[answer_cache, step_cache]<br/><small>Same meaning → saved answer,<br/>7 days</small>"]
        tools["<b>Analysis tools</b><br/>[tools.py + geo/]<br/><small>Study area, facilities, nearest,<br/>coverage gap, rates, built-up,<br/>fastest route, spatial associations,<br/>site finder, locality report, documents,<br/>GeoMOLG at a point / in an area</small>"]
        assoc["<b>Association engine</b><br/>[geo/association.py, city_rules.py]<br/><small>Inverse-distance baskets in PostGIS,<br/>weighted Apriori learned from the<br/>big cities, chance test (20 shuffles),<br/>candidate points. No LLM, no Groq.</small>"]
        site["<b>Site finder</b><br/>[geo/site_selection.py]<br/><small>Scores candidate points: rules,<br/>competitors, main roads, zoning,<br/>buildings. Top 10, sliders.</small>"]
        hub["<b>MCP hub</b><br/>[mcp_hub.py]<br/><small>One stdio session per server</small>"]

        subgraph mcp["MCP servers (separate processes)"]
            mpcbs["<b>pcbs</b><br/><small>6 tools over CSV files</small>"]
            mdocs["<b>docs</b><br/><small>Hybrid RAG search:<br/>vectors + BM25</small>"]
            mosm["<b>osm</b><br/><small>osm-mcp-server (PyPI)</small>"]
            marc["<b>arcgis</b><br/><small>GeoMOLG at a point<br/>(our own server)</small>"]
        end

        csv[("<b>PCBS CSV files</b><br/><small>pcbs_server/data/</small>")]
        idx[("<b>Docs index</b><br/><small>ChromaDB + BM25,<br/>e5 embedding model</small>")]
    end

    subgraph dbc["Docker container: db"]
        db[("<b>PostgreSQL + PostGIS<br/>+ pgRouting</b><br/><small>Localities, facilities, roads,<br/>buildings, road network, business<br/>snapshot, big-city baskets,<br/>master-plan snapshot, saved results</small>")]
    end

    subgraph ext["External services"]
        groq["<b>Groq API</b><br/><small>gpt-oss, qwen vision</small>"]
        osm["<b>OpenStreetMap</b><br/><small>Overpass, Nominatim</small>"]
        arcgis["<b>GeoMOLG ArcGIS</b><br/><small>Token service + map layers<br/>(account or public token)</small>"]
    end

    user --> fe
    fe -- "REST /api<br/>[JSON over HTTP]" --> api
    api -- "ask(question)" --> agent
    agent -- "LLM calls<br/>[HTTPS]" --> groq
    api -- "report text<br/>[HTTPS]" --> groq
    agent --> cache
    agent -- "tool calls" --> tools
    agent -- "PCBS tools" --> hub
    tools -- "docs, OSM search,<br/>GeoMOLG at a point" --> hub
    hub --> mpcbs & mdocs & mosm & marc
    mpcbs --> csv
    mdocs --> idx
    tools -- "spatial SQL<br/>[psycopg]" --> db
    api -- "/api/associations/*" --> assoc
    tools -- "spatial_associations" --> assoc
    tools -- "site_finder" --> site
    api -- "/api/site/rerank" --> site
    site -- "rules + candidates" --> assoc
    site -- "criteria SQL<br/>[psycopg]" --> db
    assoc -- "snapshot SQL<br/>[psycopg]" --> db
    cache -- "SQL" --> db
    tools -- "on-demand downloads" --> osm
    mosm --> osm
    marc -. "query + token" .-> arcgis
    tools -. "GeoMOLG area downloads<br/>(login, token)" .-> arcgis

    classDef container fill:#438dd5,stroke:#2e6295,color:#fff
    classDef store fill:#2f7d4f,stroke:#1f5535,color:#fff
    classDef external fill:#8a8a8a,stroke:#6b6b6b,color:#fff
    classDef person fill:#08427b,stroke:#052e56,color:#fff
    class fe,api,agent,tools,cache,hub,assoc,site,mosm,mpcbs,mdocs,marc container
    class db,idx,csv store
    class groq,osm,arcgis external
    class user person
```

**Key design decisions**

| Decision | Why |
|---|---|
| The LLM picks tools; it never writes SQL or computes numbers | Every number is traceable; parameterized SQL (no injection); one tested query per analysis |
| All measuring in PostGIS, in EPSG:32636 (UTM 36N) | Metres and dunams are exact; display stays in EPSG:4326 |
| MCP as the integration layer | One protocol for ready-made (OSM) and our own servers (PCBS, docs, ArcGIS); a failing server is marked unavailable, the rest keeps working |
| OSM data saved in PostGIS (national load from the Geofabrik extract) | Fast, works when OpenStreetMap is unreachable, and pgRouting needs the road network in the database |
| Saved answers keyed by meaning, exact match only | Repeated questions return in ~0.5 s with no LLM tokens; a wrong reuse is worse than recomputing |
| Two Docker containers + a seeded database | A fresh clone runs with one command (`docker compose up --build`) |
