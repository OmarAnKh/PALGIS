# PalGIS Assistant – GeoMOLG (official Ministry of Local Government layers)

How the official GeoMOLG layers reach an answer: the parts involved (architecture) and what happens on one
question (sequence). Diagrams are [Mermaid](https://mermaid.js.org/) (GitHub and VS Code draw them); Arabic UI
names are written in English inside the diagrams, as in [sequence.md](sequence.md).
Exported images (PNG, made with mermaid-cli): `docs/diagrams/img/`.

> **Status (2026-12-15):** GeoMOLG works. The account we were given is still refused by the token service
> (401 *Invalid credentials*), so the app runs on the open viewer's **public token** — no account needed; it is
> the portal's own token (note that in a demo). GeoMOLG also closes to the public most mornings; when it does,
> master-plan **land-use** answers come from a local **offline snapshot** (`master_plan` table), while the other
> layers answer "not available" until the service reopens. If GeoMOLG and the snapshot are both unavailable, the
> rest of the app keeps working (golden rule 10).

## 1. Architecture

![GeoMOLG architecture](img/geomolg_architecture.png)

```mermaid
flowchart LR
    user["<b>User</b><br/>[Person]"]

    subgraph browser["Browser"]
        fe["<b>Web app</b><br/>[React]<br/><small>Map: official layer coloured by class,<br/>table, steps + reasons</small>"]
    end

    subgraph app["Docker container: app"]
        api["<b>Backend API</b><br/>[FastAPI]<br/><small>/api/ask</small>"]
        agent["<b>Agent</b><br/>[LangChain + Groq]<br/><small>Picks the tool from the question</small>"]
        subgraph tools["Analysis tools – agent/tools.py"]
            atpoint["<b>geomolg_at_point</b><br/><small>Zone + building rules, Area A/B/C,<br/>land value… at the clicked point</small>"]
            inarea["<b>geomolg_in_area</b><br/><small>Dunams and % per class<br/>in the study area</small>"]
            builtup["<b>built_up</b><br/><small>MoLG buildings only when OSM<br/>has none or is down</small>"]
        end
        hub["<b>MCP hub</b><br/>[mcp_hub.py]"]
        mcp["<b>arcgis MCP server</b><br/>[arcgis_server/server.py]<br/><small>list_geomolg_layers,<br/>geomolg_at_point</small>"]
        client["<b>GeoMOLG client</b><br/>[arcgis_server/geomolg.py]<br/><small>at_point, features_in_box (pages of 1,000),<br/>token(): account / ready / public, memory cache</small>"]
        fb["<b>Offline fallback</b><br/>[arcgis_server/fallback.py]<br/><small>used only when the live call fails;<br/>land-use layer only</small>"]
        catalogue[("<b>layers.csv</b><br/><small>7 layers: service, layer id,<br/>field names</small>")]
        env[("<b>.env</b> (git-ignored)<br/><small>GEOMOLG_USERNAME / PASSWORD,<br/>GEOMOLG_TOKEN, GEOMOLG_PUBLIC</small>")]
    end

    db[("<b>PostGIS</b><br/>[db container]<br/><small>summarise_layer: clip to the area,<br/>measure in EPSG:32636</small>")]
    snap[("<b>master_plan</b><br/>[db container]<br/><small>offline land-use snapshot,<br/>loaded by load_master_plan.py</small>")]
    groq["<b>Groq API</b><br/>[External system]"]

    subgraph geomolg["GeoMOLG (orthophotos.geomolg.ps/adaptor + geomolg.ps viewer)"]
        viewer["<b>Public viewer config</b><br/><small>Geocortex site config (map?f=json)<br/>carries a public token</small>"]
        tokens["<b>Token service</b><br/><small>/tokens/generateToken<br/>username + password → token</small>"]
        rest["<b>REST map services</b><br/><small>/rest/services/&lt;service&gt;/MapServer/&lt;id&gt;/query<br/>answers only with a token</small>"]
    end

    user --> fe
    fe -- "question [HTTP]" --> api
    api --> agent
    agent <-- "prompt + tools / tool calls" --> groq
    agent --> atpoint & inarea & builtup
    atpoint -- "small answer at a point" --> hub --> mcp --> client
    inarea -- "many features: direct call" --> client
    builtup -. "fallback" .-> client
    catalogue -.-> client
    env -.-> client
    client -- "1a. login (POST, if account)" --> tokens
    client -- "1b. public token (GET, if no account)" --> viewer
    client -- "2. query + token + Referer (GET)" --> rest
    client -. "live failed → snapshot (land use)" .-> fb
    inarea -- "features → classes" --> db
    fb -- "zones from snapshot" --> snap
    builtup -.-> db

    classDef system fill:#1168bd,stroke:#0b4884,color:#fff
    classDef tool fill:#438dd5,stroke:#2e6295,color:#fff
    classDef store fill:#f5f5f5,stroke:#999,color:#222
    classDef external fill:#8a8a8a,stroke:#6b6b6b,color:#fff
    classDef person fill:#08427b,stroke:#052e56,color:#fff
    class fe,api,agent,hub,mcp,client,fb system
    class atpoint,inarea,builtup tool
    class catalogue,env,db,snap store
    class groq,viewer,tokens,rest external
    class user person
```

- **Point questions** go through the arcgis MCP server: one small request per layer.
- **Area questions** call `geomolg.py` directly: a town can have thousands of features, too many for MCP
  (the same reason the Overpass downloads in `agent/built_data.py` are direct).
- **Token order:** a GeoMOLG account, then a ready `GEOMOLG_TOKEN`, then the open viewer's **public token**
  (no account; `GEOMOLG_PUBLIC`). Tokens are cached in memory and re-fetched when the service rotates them (498/499).
- **Offline fallback:** when a live call fails (GeoMOLG closes to the public most mornings), the master-plan
  **land-use** layer is answered from the `master_plan` snapshot via `fallback.py`; the other layers say
  "not available". The online path is unchanged.
- **No numbers from the model:** PostGIS measures the features (golden rule 2); the model only writes the text.

## 2. Sequence – an area question

Example: «ما نسبة مناطق أ وب وج من مساحة بيت ساحور؟» ("What share of Beit Sahour is Area A, B and C?").

![GeoMOLG sequence](img/geomolg_sequence.png)

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant FE as Web app
    participant AG as Agent<br/>(+ Groq)
    participant T as Tools<br/>(tools.py)
    participant G as GeoMOLG client<br/>(geomolg.py)
    participant PV as GeoMOLG viewer<br/>(public config)
    participant TS as GeoMOLG<br/>token service
    participant AR as GeoMOLG<br/>REST services
    participant FB as Snapshot<br/>(fallback.py + master_plan)
    participant DB as PostGIS

    U->>FE: asks the question
    FE->>AG: POST /api/ask (through the backend)
    AG->>T: set_study_area("Beit Sahour")
    T->>DB: locality outline (or labelled 2 km circle)
    DB-->>T: study area
    AG->>T: geomolg_in_area(layer = "landuse")
    T->>G: features_in_box("landuse", box around the area)

    opt this layer and box were not downloaded recently
        Note over G: token(), in order
        alt account in .env (preferred)
            opt no token yet, or it ends soon
                G->>TS: POST generateToken {username, password,<br/>referer, expiration = 60 min}
                TS-->>G: {token, expires}
                Note over G,TS: 401 Invalid credentials → fall through<br/>to the next source (not retried for 5 min)
            end
        else ready GEOMOLG_TOKEN
            Note over G: token from .env (not renewed)
        else no account / token (GEOMOLG_PUBLIC = 1)
            G->>PV: GET map?f=json (open viewer site config)
            PV-->>G: config carrying a token value (cached 1 h)
        end
        loop pages of up to 1,000 features (stop at 20,000)
            G->>AR: GET .../MapServer/0/query<br/>box, inSR/outSR = 4326, f = geojson, token, Referer
            opt 498 / 499 (token refused or rotated)
                G->>G: get a fresh token (login or re-fetch public), query once more
            end
        end
        alt live service answered
            AR-->>G: GeoJSON features in lon/lat
            G->>G: keep the category fields (layers.csv),<br/>cache the download in memory
        else live call failed (GeoMOLG closed in the morning)
            alt layer is landuse
                G->>FB: land-use zones in the box
                FB->>DB: SELECT from master_plan (offline snapshot)
                DB-->>FB: zones
                FB-->>G: features (source = local snapshot)
            else any other layer
                G-->>T: not_available (GeoMOLG closed, no snapshot)
                Note over T,AG: the steps below are skipped —<br/>answer says GeoMOLG is not available
            end
        end
    end
    G-->>T: {status ok, features, count, source}
    T->>DB: summarise_layer(area, features, polygon)
    Note over DB: clip to the study area, measure in EPSG:32636:<br/>dunams and % per class
    DB-->>T: classes + map shapes
    T->>T: map layer coloured by class, table,<br/>tool log with the reason of each step
    T-->>AG: {area_dunams, classes, covers_percent,<br/>note: source = GeoMOLG (live or local snapshot)}

    AG->>AG: Groq writes the answer (numbers only from the tool)
    AG-->>FE: answer + map + table + steps
    FE-->>U: shows the answer and "How did we get this result?"
```

For a **point** question («كم طابقاً يُسمح بالبناء هنا؟», "How many floors can I build here?") the steps are the same
up to the query, with three differences:
- the call goes through the arcgis MCP server (`geomolg_at_point`);
- there is one query per layer at the point (`f = json`, no geometry);
- there is no PostGIS step;
- if GeoMOLG is closed, the land-use **zone** still comes from the snapshot (zone name only — the live service has
  the building rules, the snapshot does not).
