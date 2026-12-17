# PalGIS Assistant – What happens on a request

Mermaid sequence diagrams (GitHub and VS Code draw them). Exported images (PNG, made with mermaid-cli): `docs/diagrams/img/`.
Arabic UI names are written in English inside the diagrams (images do not draw mixed Arabic/English text correctly).

## 1. Asking a question – `POST /api/ask`

Example: «كم عدد الصيدليات في نابلس؟» ("How many pharmacies are in Nablus?").

![Asking a question](img/sequence_ask.png)

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant FE as Web app<br/>(React, in the browser)
    participant API as Backend<br/>(FastAPI)
    participant AG as Agent<br/>(PalGISAgent)
    participant AC as Saved answers<br/>(answer_cache)
    participant LLM as Groq<br/>(gpt-oss)
    participant T as Analysis tools<br/>(tools.py + geo/)
    participant MCP as MCP servers<br/>(PCBS, docs, OSM)
    participant DB as PostGIS +<br/>pgRouting
    participant OSM as OpenStreetMap<br/>(Overpass, Nominatim)

    U->>FE: types a question (map selection optional)
    FE->>API: POST /api/ask {question, language, refresh}<br/>header X-Session-Id
    API->>API: lock this user's session, detect the reply language
    API->>AG: ask(session, question, refresh)

    rect rgb(235, 243, 255)
    Note over AG,AC: Saved results (agent/answer_cache.py)
    AG->>LLM: what does the question mean? (gpt-oss-20b, JSON)
    LLM-->>AG: {task, asks, places, facility types, numbers, uses_map}
    AG->>AG: places → PCBS codes, add the map selection if the answer can depend on it,<br/>key = SHA-256, data_version = hash(data, prompt, tools)
    opt not a refresh ("Recompute" button)
        AG->>AC: lookup(key, data_version, younger than 7 days)
        AC->>DB: SELECT … FROM answer_cache
        DB-->>AC: saved answer or nothing
    end
    Note right of AG: if the meaning call fails, the cache is skipped<br/>and the question is answered normally
    end

    alt saved answer found
        AC-->>AG: answer, view, tool log, session changes
        AG-->>API: saved answer + steps, marked "cached" (≈0.5 s, no tools, no big model)
    else not saved, or refresh
        AG->>LLM: system prompt + last 4 turns + question + 19 tool schemas (gpt-oss-120b)
        Note over AG,LLM: if Groq refuses (rate limit), the whole step is run again<br/>once with gpt-oss-20b and a ⏳ notice is shown
        loop until the model gives its answer (max 6 tool calls)
            LLM-->>AG: tool call(s) with arguments + "reason"
            alt PCBS figures (population, census, enrolment)
                AG->>MCP: PCBS tool (stdio)
                MCP-->>AG: {value, unit, year, data_type, source}
            else spatial analysis or document search
                AG->>T: run the tool (its reason is kept for the log)
                opt documents
                    T->>MCP: docs search_documents (hybrid RAG)
                    MCP-->>T: passages + title, page, article
                end
                opt facilities / roads / buildings not saved yet
                    T->>OSM: download (or geocode a place name)
                    OSM-->>T: features
                    T->>DB: save them
                end
                T->>DB: spatial SQL in EPSG:32636, pgRouting<br/>(heavy steps reused from step_cache)
                DB-->>T: counts, areas, distances, GeoJSON
                T->>T: put map layers / table / chart in session.view
                T-->>AG: short JSON summary (raw data is not sent to the LLM)
            end
            AG->>AG: log the step + reason ("How did we get this result?" panel)
            AG->>LLM: tool results
        end
        LLM-->>AG: final answer text (in the user's language)
        AG->>AC: store, if worth saving<br/>(no error, no failed step, no question back to the user)
        AC->>DB: INSERT … ON CONFLICT
        AG-->>API: answer + view + tool log
    end

    API->>API: keep a snapshot of this answer (for its report)
    API-->>FE: state JSON: messages, map layers, table, chart, citations, steps
    FE-->>U: answer, map, table/chart, sources,<br/>steps with "Why?", ⚡ if it was saved
```

## 2. The answer report – `GET /api/report/answer/{id}`

![Answer report](img/sequence_report.png)

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant FE as Web app
    participant API as Backend<br/>(answer_report.py)
    participant AI as ai_report.py
    participant LLM as Groq<br/>(qwen vision)

    U->>FE: clicks "Answer report"
    FE->>API: GET /api/report/answer/{id}?lang=ar
    API->>API: load the answer snapshot, draw the map and chart as PNG
    alt report text already written for this answer and language
        API->>API: reuse it
    else first time (or ?refresh=true)
        API->>AI: question, answer, tool results (JSON), map PNG
        AI->>LLM: write title, summary, findings, ≤3 recommendations, data notes
        LLM-->>AI: report text (JSON)
        AI->>AI: check_numbers: drop every sentence with a number not in the inputs
        AI-->>API: checked text (or nothing → data-only report)
    end
    API-->>FE: one-page HTML (map, table, steps + reasons, sources)
    U->>FE: Print → Save as PDF
```

## 3. Spatial associations – `POST /api/associations/analyze`

The Associations page does not use the LLM agent and needs no Groq key. The chat tool
`spatial_associations` calls the same engine and links to this page. Results are never answer-cached.

![Associations analysis](img/sequence_associations.png)

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant FE as Associations page<br/>(React, in the browser)
    participant API as Backend<br/>(FastAPI)
    participant EN as Association engine<br/>(geo/association.py)
    participant DB as PostGIS<br/>(business snapshot)

    U->>FE: picks a study area, categories, cell size, optional target
    FE->>API: POST /api/associations/analyze {categories, cell_size_m, target, thresholds}<br/>header X-Session-Id
    API->>API: read this user's study area (400 if none)
    API->>EN: analyze(area, categories, cell_size_m, target)
    EN->>DB: open one REPEATABLE READ snapshot, 45 s timeout
    EN->>DB: latest business_snapshot (data_required if missing or stale)
    EN->>DB: clip area to coverage, build the metric grid, assign each point once
    DB-->>EN: one basket of categories per cell (empty cells included)
    EN->>EN: Apriori up to three categories, rules with support, confidence and lift
    opt a target category was chosen
        EN->>EN: candidate cells (match an antecedent, no mapped target in the cell)
        EN->>DB: straight-line distance to the nearest mapped target
    end
    EN-->>API: cells, rules, candidates, category counts, snapshot metadata
    API-->>FE: analysis JSON (not answer-cached)
    FE-->>U: rules list, grid on the map, a selected rule and its candidates, CSV export
```
