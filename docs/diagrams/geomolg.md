# PalGIS Assistant – GeoMOLG (official Ministry of Local Government layers)

How the official GeoMOLG layers reach an answer: the parts involved (architecture) and what happens on one
question (sequence). Diagrams are [Mermaid](https://mermaid.js.org/) (GitHub and VS Code draw them); Arabic UI
names are written in English inside the diagrams, as in [sequence.md](sequence.md).
Exported images (PNG, made with mermaid-cli): `docs/diagrams/img/`.

> **Status (2026-12-10):** the code is ready and tested offline (fake ArcGIS server), but we have no working
> access yet: the account we were given is refused by the token service (401 *Invalid credentials*) and the
> ready token by the layers (498 *Invalid Token*). Until the Ministry fixes the account, every GeoMOLG step
> answers "not available" and the rest of the app keeps working (golden rule 10).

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
        client["<b>GeoMOLG client</b><br/>[arcgis_server/geomolg.py]<br/><small>at_point, features_in_box (pages of 1,000),<br/>token(): login + renew, memory cache 24 h</small>"]
        catalogue[("<b>layers.csv</b><br/><small>7 layers: service, layer id,<br/>field names</small>")]
        env[("<b>.env</b> (git-ignored)<br/><small>GEOMOLG_USERNAME / PASSWORD<br/>or GEOMOLG_TOKEN, REFERER</small>")]
    end

    db[("<b>PostGIS</b><br/>[db container]<br/><small>summarise_layer: clip to the area,<br/>measure in EPSG:32636</small>")]
    groq["<b>Groq API</b><br/>[External system]"]

    subgraph geomolg["GeoMOLG – ArcGIS Server 10.71 (orthophotos.geomolg.ps/adaptor)"]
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
    client -- "1. login (POST)" --> tokens
    client -- "2. query + token + Referer (GET)" --> rest
    inarea -- "features → classes" --> db
    builtup -.-> db

    classDef system fill:#1168bd,stroke:#0b4884,color:#fff
    classDef tool fill:#438dd5,stroke:#2e6295,color:#fff
    classDef store fill:#f5f5f5,stroke:#999,color:#222
    classDef external fill:#8a8a8a,stroke:#6b6b6b,color:#fff
    classDef person fill:#08427b,stroke:#052e56,color:#fff
    class fe,api,agent,hub,mcp,client system
    class atpoint,inarea,builtup tool
    class catalogue,env,db store
    class groq,tokens,rest external
    class user person
```

- **Point questions** go through the arcgis MCP server: one small request per layer.
- **Area questions** call `geomolg.py` directly: a town can have thousands of features, too many for MCP
  (the same reason the Overpass downloads in `agent/built_data.py` are direct).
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
    participant TS as GeoMOLG<br/>token service
    participant AR as GeoMOLG<br/>REST services
    participant DB as PostGIS

    U->>FE: asks the question
    FE->>AG: POST /api/ask (through the backend)
    AG->>T: set_study_area("Beit Sahour")
    T->>DB: locality outline (or labelled 2 km circle)
    DB-->>T: study area
    AG->>T: geomolg_in_area(layer = "abc_areas")
    T->>G: features_in_box("abc_areas", box around the area)

    alt no username/password and no GEOMOLG_TOKEN in .env
        G-->>T: not_available (reason in Arabic and English)
        T-->>AG: not_available
        Note over AG: answer says GeoMOLG is not available<br/>(never saved in the answer cache)
    else access is set
        opt this layer and box were not downloaded in the last 24 h
            alt username + password (preferred)
                opt no token yet, or it ends in less than 5 min
                    G->>TS: POST generateToken {username, password,<br/>client=referer, referer, expiration=60 min}
                    TS-->>G: {token, expires}
                    Note over G,TS: 401 Invalid credentials → "login failed",<br/>not tried again for 5 min (the account could lock)
                end
            else only GEOMOLG_TOKEN
                Note over G: ready token from .env (cannot be renewed)
            end
            loop pages of up to 1,000 features (stop at 20,000)
                G->>AR: GET ABC_Areas_JurisdictionBorders_07/MapServer/0/query<br/>box, inSR/outSR = 4326, f = geojson, token, Referer
                opt 498 / 499 (token refused) and we can log in
                    G->>TS: POST generateToken (new token)
                    TS-->>G: new token
                    G->>AR: the same query, once more
                end
                AR-->>G: GeoJSON features in lon/lat
            end
            G->>G: keep the category fields (layers.csv),<br/>save the download in memory for 24 h
        end
        G-->>T: {status ok, features, count, truncated}
        T->>DB: summarise_layer(area, features, polygon)
        Note over DB: clip to the study area, measure in EPSG:32636:<br/>dunams and % per class (A, B, C)
        DB-->>T: classes + map shapes
        T->>T: map layer coloured by class, table,<br/>tool log with the reason of each step
        T-->>AG: {area_dunams, classes, covers_percent,<br/>note: source = GeoMOLG, MoLG}
    end

    AG->>AG: Groq writes the answer (numbers only from the tool)
    AG-->>FE: answer + map + table + steps
    FE-->>U: shows the answer and "How did we get this result?"
```

For a **point** question («كم طابقاً يُسمح بالبناء هنا؟», "How many floors can I build here?") the steps are the same
up to the query, with three differences:
- the call goes through the arcgis MCP server (`geomolg_at_point`);
- there is one query per layer at the point (`f = json`, no geometry);
- there is no PostGIS step.
