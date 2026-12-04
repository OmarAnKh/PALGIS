# New React UI — Phase 1 plan

**Status:** approved 2026-12-04 ("you make the decisions"): every suggestion in §6 was taken, and
decision 9 is **yes** (live tool steps by polling, Phase 5).
**Phase 2 (foundation) done 2026-12-04.** The old chat, map, sidebar, report and documents components still
run inside the new shell (styles in `src/legacy.css`, scoped under `.legacy`) until Phases 3–5 replace them.
Below 640 px the study-area chip is hidden from the top bar; Phase 3 shows it in the chat header there.
Brief: [docs/ui_redesign_prompt.md](../ui_redesign_prompt.md). The current UI's screenshots are in [before/](before/).
`GET /api/status` (backend change 2) moved to Phase 2, because the status dot is built there.

---

## 1. What I checked

- I read `CLAUDE.md`, `README.md`, `backend/main.py`, `backend/report.py`, `backend/sessions.py`, all of
  `frontend/src/`, and the parts of `agent/` that fill `S.view`, the report and the tool log.
- I ran the app in Docker (SAMPLE PCBS data; osm, pcbs, docs and arcgis all `ok`), asked demo question 1
  (13.6 s) and demo question 4 (34.6 s), opened Report and Documents, switched to English, and
  resized the window to 1280, 768 and 390 px.
- The screenshots confirm the problems in brief §3. Other things I found:
  - At 390 px the sidebar fills the first screen, so the chat starts below it (`before/10_ar_390.png`).
  - After a rules question the map still shows the previous answer's layers. The agent keeps them on
    purpose for follow-up questions, so the new UI labels which question the map is showing.
  - A click anywhere on the map sets a new study area, which is easy to do by accident.
  - The model did not output `【…】` markers in this run, but they still need to be removed when it does.
  - The current bundle is a single 1.3 MB JavaScript file.

## 2. Libraries

| Add | Why |
|---|---|
| `tailwindcss` 4 + `@tailwindcss/vite` | Logical classes (`ms-`, `pe-`, `start-`) work in both RTL and LTR with one set of styles. Colours, fonts and spacing are defined once in a `@theme` block. Replaces `styles.css`. |
| shadcn/ui, copied: button, badge, tooltip, popover, sheet, tabs, toggle-group, slider, command, collapsible, skeleton, sonner | Accessible dialogs, sheets, tabs and similar parts with keyboard and focus handling already built in. They are built on `radix-ui` (+ `class-variance-authority`, `clsx`, `tailwind-merge`). Radix's `DirectionProvider` makes arrow keys follow RTL. Only these 12 files are copied, into `components/ui/`. |
| `lucide-react` | Icons, bundled at build time (no CDN). Only the icons we use end up in the bundle. |
| `@tanstack/react-query` | Server data (meta, status, documents, passages, report data) with caching, retries and loading/error states. |
| `react-leaflet-cluster` 4 | Groups nearby markers when zoomed out. It supports react-leaflet 5 and React 19. |
| `@fontsource/ibm-plex-sans-arabic` (text, includes Latin) + `@fontsource/noto-kufi-arabic` (headings) | Fonts served from our own build, so the Google Fonts `<link>` in `index.html` can go. |
| `html-to-image` | The chart's "Download PNG" button. It embeds the fonts, so Arabic labels survive. |
| dev: `vitest`, `@testing-library/react`, `@testing-library/user-event`, `jsdom`, `@playwright/test`, `oxlint` | Tests and linting. |

Kept: `react-leaflet`, `@geoman-io/leaflet-geoman-free`, `recharts`, `react-markdown`.

**Where I changed the brief's suggestions:**
- **No TanStack Table.** A plain hook, `useFacilityTable`, does search, type filter, sorting, paging and
  column visibility in about 80 lines of `useMemo` and `useState`. There are at most a few hundred rows,
  plain code is easier to explain in the demo, and TanStack Table v9 is a new major version with few
  tutorials. If you want it anyway, I'd use v8.
- **Oxlint instead of ESLint.** `typescript-eslint` supports TypeScript < 6.1, and this repo uses
  TypeScript 7.0. Oxlint needs no TypeScript package, has the React hooks rules (`rules-of-hooks`,
  `exhaustive-deps`) built in, and is one dev dependency.
- **No react-router.** A 15-line hash router (`#/`, `#/report`, `#/documents`) makes the browser's back
  button work and needs no backend change. FastAPI's `StaticFiles` would not serve `index.html` at `/report`.
- **No global command palette.** It isn't in the feature list. The `command` component is used only for
  the locality search.

## 3. Backend changes

All of them only add things. Each one gets a test in `backend/tests/test_api.py`, and the existing
tests stay as they are.

1. **Assistant messages get `model` and `time`** (ISO time). User messages stay the same, because
   `test_answer_language_follows_the_question` compares them exactly. So timestamps appear on answers only.
2. **`GET /api/status`** returns `{servers, database: "ok" | error text, model, fallback_model}`. The
   status dot and the "server unreachable" banner poll it every 30 s. `/api/health` stays as it is,
   because the Docker healthcheck uses it.
3. **`GET /api/report/data`** returns the report dict as JSON, plus `sample`, `prepared` (date) and
   `governorate_en`. It gives 404 if there is no report. The React report page uses it. The HTML endpoint
   stays and becomes the "Download HTML" button.
4. **`GET /api/documents/search?q=&top_k=5`** calls the Docs server's `search_documents` directly
   (no LLM), for the search box on the Documents page.
5. **Phase 5, only if you approve it: `GET /api/progress`** returns the tool steps finished so far for
   the question being answered. The app polls it once a second while waiting, so the timeline fills in
   live. `/api/ask` needs 3 extra lines to record where the question's log starts. This is polling, not
   streaming: the agent does not change, and it is simple to explain.

No change to the agent, the MCP servers, the prompts or the geometry code.

## 4. Component tree

```
src/
  main.tsx                 providers: QueryClient, I18n, Radix DirectionProvider, Toaster
  app/
    App.tsx                top bar + current page (report and documents pages lazy-loaded)
    TopBar.tsx             logo · PageSwitcher · StudyAreaChip · SampleBadge · StatusIndicator · LanguageToggle
    AssistantPage.tsx      layout (chat | map + results drawer); owns map⇄table selection state
    useHashPage.ts         #/ · #/report · #/documents
    useConversation.ts     AppState + actions: ask, stop, retry, setArea…, clear, buildReport;
                           keeps each answer's view (layers, table, chart, stats) for "show on map"
  api/
    client.ts              fetch + X-Session-Id + timeout + typed ApiError (offline, timeout, 429, 503, …)
    queries.ts             useMeta, useStatus, useDocuments, usePassage, useReportData, useDocumentSearch
  components/ui/           the 12 shadcn/ui files
  features/
    chat/        ChatPanel (header: report, clear) · MessageList · UserMessage · AssistantMessage ·
                 AnswerMarkdown · KeyFigures · CitationChips · SourceChips · ToolTimeline · NoticeCallout ·
                 FollowUpChips · MentionedFacilities · ExampleQuestions · Composer · ThinkingIndicator
    study-area/  StudyAreaPanel (LocalityPicker · PointRadiusForm · DrawAreaForm)
    map/         MapView · BasemapSwitcher · LayerControl · FacilityMarkers (clusters, SVG pins) ·
                 FacilityPopup · AreaLayers (study area, served, gap) · MapToolbar (zoom to area / results,
                 full screen) · DrawControls · PointPicker
    results/     ResultsDrawer · FacilitiesTable (+ useFacilityTable) · StatsPanel · ChartPanel · ComparisonPanel
    report/      ReportPage · ReportPaper · ReportMap · ReportChart · print.css
    documents/   DocumentsPage · DocumentSearch · PassageSheet (also used by citation chips)
    system/      StatusIndicator · SampleBadge · OfflineBanner · RegionErrorBoundary · EmptyState
  i18n/          en.ts · ar.ts (typed: same keys) · index.ts (useI18n, t, type and subtype names)
  lib/           format.ts (numbers, metres, dunams, %, time) · citations.ts (strip 【…】 → tool refs) ·
                 figures.ts (key figures from a view) · followups.ts · facilities.ts · colors.ts · csv.ts ·
                 toolNames.ts (plain-language tool names in both languages)
  types.ts
```

How data moves:
- **Conversation state:** `useConversation` holds `AppState`, which the backend sends back after every
  request, as it does today. `api.ask` gets an `AbortController` for the Stop button.
- **Map, table and chat linking:** `AssistantPage` keeps `selectedFacilityId` and `hoveredFacilityId`
  (OSM ids such as `node/123`) and passes them down as props. A table row, a marker and a "mentioned
  facility" chip all set the same state.
- **Facilities table rows** come from the map layers' features. These are the same facilities the
  backend puts in `view.table`, but the features also carry `lat`, `lon` and `osm_id`, which linking
  and OSM links need. No backend change.
- **Key figures** are read from `view.stats` (PCBS value, year, type, source), `view.table` (gap
  dunams and %, rates) and layer counts. The report answer has no `stats` rows, so its chips (2026
  projected population with source, change %, gap %) come from `/api/report/data`. The browser shows
  these numbers but never calculates new ones (golden rule 2).
- **Error callouts:** agent error answers start with "⚠️" and the fallback-model notice starts with "⏳".
  The app styles these as callouts, so no backend change is needed.

## 5. Layout and look

- **≥ 1280 px:** chat on the start side (right in Arabic), 440 px wide and resizable by dragging (width
  saved in the browser); the map fills the rest; the results drawer at the bottom of the map can be
  collapsed, half open or full height.
  **768–1279 px:** chat 360 px, results drawer as tabs. **< 768 px:** a Chat / Map / Results switch,
  with the composer fixed at the bottom.
- **Colours** (checked against WCAG AA): primary `#1f5fbf`; slate greys; schools blue `#1d6fd8`, health
  red `#d32f2f`, pharmacies green `#2e9e44`, parks dark green `#2d6a2d`; gap red with hatching (an SVG
  pattern); served area green at 18 % opacity; warnings amber text `#92400e` on `#fef3c7`.
- **Markers:** an SVG pin per type with a different icon inside (graduation cap, cross, pill, tree), so
  colour is never the only difference between types.
- **Numbers:** `Intl.NumberFormat` with tabular figures. One constant in `lib/format.ts` switches Arabic
  mode between Western digits (default) and Arabic-Indic digits.
- **Basemaps:** OSM standard, CARTO light (free, no key) and satellite (see decision 4). "© OpenStreetMap
  contributors" is always shown.

## 6. Decisions I need from you

1. **Stop button.** The brief says to cancel the request in the browser. The server cannot be stopped
   without changing the agent, so it finishes the answer anyway, and the answer appears at the next
   refresh. A new question waits until the old one is done (one request per user at a time).
   *I suggest:* keep it browser-only and say so in a small note ("stopped waiting; the answer may still
   appear").
2. **"Show on map" for older answers.** The backend keeps only the latest view. *I suggest:* keep each
   answer's view in browser memory. After a page reload, only the latest answer has "show on map" and
   figure chips. Storing a view per message on the server would send all those map layers with every
   request.
3. **Map clicks set a point only in point mode** (crosshair cursor, turned on from the study-area panel,
   the map toolbar or an example question). This changes current behaviour, where any click sets a point.
4. **Satellite basemap.** Esri World Imagery works without a key, but its terms of use are Esri's.
   *I suggest:* include it with Esri attribution for the university demo. Say no and I'll leave it out.
5. **"Difference highlighted" in the comparison panel.** *I suggest:* mark the higher value, without
   calculating a new number in the browser (golden rule 2). If you want "+0.22 per 1,000", a tool must
   return that number.
6. **Facilities named in an answer** are shown as chips under the answer ("On the map: …") that fly to
   the facility. Making the names inside the text clickable is harder to build and to explain.
7. **i18n split** into `src/i18n/ar.ts` and `en.ts`. I'll update CLAUDE.md rule 11, which names
   `frontend/src/i18n.ts`.
8. **Playwright smoke test** replays recorded API answers (`page.route`), so it works offline like the
   Python tests. It runs on your machine with the Chrome you already have, not in Docker.
9. **Live tool steps** with `/api/progress` in Phase 5: yes or no?

## 7. Phases

| Phase | What I'll build and check |
|---|---|
| 2. Foundation | Tailwind, shadcn/ui, fonts, colours and fonts in one place, i18n split, top bar, page switching, language toggle, status dot (`/api/status`), sample badge. **Risk to check first:** `docker compose build` on Alpine with the native Tailwind binaries and a lockfile made on Windows. |
| 3. Chat + study area | Brief §6.1–6.2 plus backend changes 1 and 2. |
| 4. Map + results | Brief §6.3–6.4. CSV checked in Excel with Arabic. |
| 5. Report + documents | Brief §6.5–6.6, backend changes 3 and 4 (and 5 if approved). The Ramallah report printed to PDF on A4. |
| 6. Polish + tests | Brief §6.7, accessibility, Vitest and Playwright tests, bundle size (now 1.3 MB in one file; aim for a smaller first download, with report, documents and chart loaded later). |

After each phase: screenshots in both languages at 1440, 1280, 768 and 390 px (Playwright with the
installed Chrome), `npm run build`, and `docker compose run --rm app pytest`.
