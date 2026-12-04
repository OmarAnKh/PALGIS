# Build prompt — PalGIS Assistant: new React UI

## 1. Your role and how to work

You are a senior frontend engineer and product designer. Rebuild the PalGIS Assistant web UI in
`frontend/` into a polished, comprehensive, professional GIS decision-support interface. The
current UI works but looks like a basic prototype (see Section 3).

Before writing any code:
1. Read `CLAUDE.md`, `README.md`, `backend/main.py`, `backend/report.py`, `frontend/src/types.ts`,
   `frontend/src/api.ts`, `frontend/src/i18n.ts` and every file in `frontend/src/components/`.
2. Run the app (`docker compose up --build`, then http://localhost:8000) and click through every page.
3. Write a short plan: the component tree, the new libraries and why, and any backend change you
   need. **Stop and show me the plan before building.**

Then work in the phases in Section 10. After each phase, stop and report: what you built, how to
see it, screenshots if you can take them, and any assumptions. If something here is unclear or
conflicts with the existing code, say so and propose the simplest option. Do not silently invent
behaviour.

The team is three university students who must understand and present this code. Prefer clear,
well-named components and plain hooks over clever abstractions. Comment anything non-obvious.

---

## 2. Project context (do not change these)

- **Backend:** FastAPI in `backend/main.py`, served on port 8000. It also serves the built React app.
  Every request sends an `X-Session-Id` header (a random id the browser keeps).
  Endpoints: `GET /api/meta`, `GET /api/state`, `POST /api/ask`, `POST /api/area/locality|point|polygon|radius`,
  `POST /api/clear`, `POST /api/report`, `GET /api/report?lang=`, `GET /api/documents`, `GET /api/passage`, `GET /api/health`.
- **Keep the API contract.** Reuse the existing request and response shapes. You may add small,
  backward-compatible backend changes only if the UI truly needs them (for example a streaming
  endpoint or an extra field). List each one in your plan, and keep the existing tests passing.
- **Data rules the UI must respect** (from `CLAUDE.md`):
  - Never show SAMPLE PCBS data as official. Keep a clear but tasteful sample-data warning
    everywhere figures appear (header badge, report, stat cards).
  - OSM facilities are always "mapped facilities" (المرافق المسجّلة على الخريطة) that may be incomplete.
  - Every figure shows its source, year and type (census / projection / governorate-level).
  - Document answers show citations (title, page, article), and the user can open the full page text.
  - "© OpenStreetMap contributors" is always visible on the map and in the report.
  - The UI never crashes. Server down, rate limit (429), timeout and network errors all show a clear
    message in the current language, and the rest of the app keeps working.
- **Languages:** Arabic (default, right-to-left) and English (left-to-right), switchable at any time.
  Arabic is the primary audience. Design it RTL-first, then check LTR.
- **Pilot scope:** Ramallah and Al-Bireh only. Facility types: schools, health, pharmacies, parks/playgrounds.
  Do not add features outside the existing scope (no accounts, no data editing, no routing).

---

## 3. Problems in the current UI (fix all of them)

From the current screens:
1. Generic look: plain white cards, default spacing, weak typography and hierarchy; it reads as a demo.
2. The answer text shows raw model citation markers like `【locality_report】`. Strip any
   `【…】` / `[tool_name]` markers before rendering. Better still, turn tool references into small
   "source" chips linked to the tool log.
3. Answers are walls of text. Key numbers are not visually separated from the explanation.
4. The map, the table and the answer are not linked: clicking a table row or a facility in the
   answer does nothing on the map, and the reverse.
5. The table under the map is long and unstructured: no search, no filter by type, no sorting
   indicators, no paging, and there are duplicate-looking names.
6. The report page is an iframe-like block with a long scroll, small type, and a list of
   "184 more facilities" text. The map and chart in the report are static images with weak styling.
7. The study area is only a small caption line. The user cannot easily see or change what area,
   radius or drawn polygon is active.
8. The "Send" button looks disabled. There is no keyboard hint, no "thinking" state showing which
   tools are running, and no way to stop or retry.
9. The tool log («كيف حصلنا على هذه النتيجة؟») is a plain table. It is the project's core
   transparency feature and deserves a clear, readable timeline.
10. The legend covers part of the map. Layer visibility is only in the sidebar, far from the map.
11. No real empty states, loading skeletons, or error states. Server status is hidden in a collapsed panel.
12. It does not work well on narrow screens (laptops at 1280 px, tablets).

---

## 4. Design direction

- **Feel:** a modern, calm, trustworthy government/GIS analytics tool. Think of a clean planning
  dashboard: generous whitespace, clear hierarchy, restrained colour, data first.
- **Brand palette:** a deep blue primary (keep close to the current `#1f5fbf`), neutral greys,
  and semantic colours used consistently everywhere: schools blue, health red, pharmacies green,
  parks dark green, coverage gap red, served area translucent green, warnings amber.
  All text meets WCAG AA contrast.
- **Typography:** an Arabic-first font pair, for example IBM Plex Sans Arabic or Noto Kufi Arabic for
  headings and Noto Naskh Arabic or IBM Plex Sans Arabic for body, with Latin fallbacks. Self-host the
  fonts (from npm `@fontsource/...`), so the app does not depend on Google Fonts at runtime. Use
  tabular figures for numbers.
- **Numbers:** format with `Intl.NumberFormat` for the current locale (`ar-PS` or `en`). Let the
  team choose Arabic-Indic (٤٧٬٠٢١) or Western digits in Arabic mode with a single setting;
  default to Western digits.
- Light theme first. A dark theme is a nice-to-have (Phase 6), not required.

### Suggested stack additions (justify in your plan; change if you have a better simple option)
- **Tailwind CSS v4** with logical properties (`ms-`, `me-`, `ps-`, `pe-`, `start-`, `end-`), so RTL
  and LTR work without duplicate styles.
- **shadcn/ui** (Radix primitives) for accessible dialogs, sheets, tabs, tooltips, dropdowns, toasts,
  command palette. Copy only the components you use.
- **lucide-react** for icons.
- **TanStack Query** for server state (meta, state, documents), with retries and loading/error states.
- **TanStack Table** for the data table (sorting, filtering, paging, column visibility).
- Keep **react-leaflet**, **leaflet-geoman** and **Recharts** unless you have a strong reason to switch.
- **Vitest + React Testing Library** for unit tests, and **Playwright** for one end-to-end smoke test.

---

## 5. Layout

### App shell
- **Top bar:** logo and name, a page switcher (Assistant · Report · Documents), the active study area
  as a clickable chip (opens the study-area panel), a sample-data badge (amber, with a tooltip
  explaining), a server-status indicator (green/amber/red dot with a popover listing each MCP server,
  the database and the Groq model), and the language toggle.
- **Assistant page, desktop (≥ 1280 px):** three regions. The chat panel is on the start side
  (right in Arabic), about 420–480 px wide and resizable. The map fills the rest. A results drawer
  sits at the bottom of the map area and can be collapsed, half-open or full-height.
- **Tablet and laptop (768–1279 px):** chat and map side by side with a narrower chat; results
  drawer as tabs.
- **Narrow (< 768 px):** tabs or a segmented control for Chat / Map / Results; the composer stays
  fixed at the bottom.
- The left sidebar from the current UI goes away. Its controls move to where they are used:
  locality, radius and drawing go to the study-area panel; facility types go to the map layer control;
  report and clear go to the chat header.

---

## 6. Features by area

### 6.1 Study-area panel (a popover or side sheet)
- Three modes, as a segmented control: **Locality** (searchable combobox of localities with Arabic
  and English names and governorate), **Point + radius** (instructions, current coordinates, radius
  slider with number input, 50–5000 m), **Draw area** (start drawing, clear, area in dunams).
- Show the boundary source and an "approximate boundary" badge when it applies.
- Changing the area calls the existing `/api/area/*` endpoints and updates the map immediately.

### 6.2 Chat
- Message bubbles with clear user vs. assistant styling, timestamps and the model used.
- Assistant answers render Markdown safely (no raw HTML). Strip raw citation markers (Section 3.2).
- **Key figures card:** when an answer's view includes figures (population, counts, rates, gap %),
  show them as compact stat chips above or below the text, each with its source and year in a tooltip.
- **Citations ("المصادر"):** compact chips with title, page and article. Clicking one opens a side
  sheet with the full page text (from `/api/passage`), the cited passage highlighted, and the source link.
- **"How did we get this result?":** a collapsible vertical timeline. Each step shows an icon per
  server (OSM, PCBS, Docs, ArcGIS, PostGIS/helpers), the tool name in plain language, the inputs,
  a one-line result, and the duration. Show the total time and number of tool calls.
- **Composer:** auto-growing textarea, Enter to send, Shift+Enter for a new line, a clearly
  enabled Send button, a character limit hint, and a "Stop" button while waiting (cancel the
  request on the client).
- **Waiting state:** a typing indicator with rotating friendly status lines ("reading the population
  tables…", "finding mapped health facilities…"). If you add a streaming endpoint (see Phase 5),
  show the real tool calls live as they happen.
- **Message actions:** copy answer, retry, "show on map" (re-applies that answer's layers), and
  "open report" when `has_report` is true.
- **Notices** (rate limit / fallback model / source unavailable) as inline callouts, not plain text.
- **Example questions** on first load: a grid of cards grouped by Facilities, Statistics,
  Combined analysis and Rules documents, each with an icon. Clicking one sends it. Questions that
  need a point say so and switch the map to point mode.
- **Follow-up suggestion chips** after an answer (e.g. «غيّر المسافة إلى 800 متر», «قارن مع البيرة»,
  «أعطني تقريراً»), chosen from simple rules on the last tools used. No extra LLM calls.

### 6.3 Map
- Basemap switcher: OSM standard, a light/grey basemap, and satellite if a free no-key source exists
  (otherwise skip satellite and say so). Always keep "© OpenStreetMap contributors".
- Layers: study area (outline), served area (translucent green), coverage gap (red, hatched or
  semi-transparent), facility markers by type. A compact, collapsible **layer and legend control** on
  the map with toggles and counts per layer, which replaces the sidebar checkboxes.
- **Markers:** custom SVG pins per facility type (not default Leaflet icons). Cluster markers when
  zoomed out (`react-leaflet-cluster` or similar). Hover shows the name; click opens a styled popup:
  name (Arabic and English when available), type, distance, and the OSM id as a link to openstreetmap.org.
- **Linking:** hovering or selecting a table row highlights and pans to the marker; clicking a marker
  highlights its table row. Facilities named in an answer can be clicked to fly to them.
- Click to set a point (with a crosshair cursor in point mode), draw polygons with geoman, a radius
  circle preview, a scale bar, zoom-to-study-area and zoom-to-results buttons, and a full-screen toggle.
- Fit bounds to the new results after every answer, with a smooth animation.
- Gap layer tooltip: gap area in dunams and % of the study area, and the distance used.

### 6.4 Results drawer (bottom of the map)
Tabs, each with a count badge:
- **Facilities:** TanStack Table with search, type filter chips, sortable columns (name, type,
  category, distance), paging or virtual scrolling, column visibility, CSV export with an Arabic-safe
  BOM, and row ↔ marker linking. Mark facilities with no name as "unnamed" (بدون اسم) in muted text.
- **Statistics:** PCBS figures as cards or a table with value, unit, year, type badge
  (census / projection / governorate), and source link.
- **Chart:** the Recharts chart for the current view (population trend line, per-1,000 comparison
  bars, population-change bars). Arabic-aware axes and tooltips, locale number formatting,
  semantic colours, a title, a source note, and a "download PNG" button.
- **Comparison:** when two localities are compared, a side-by-side card layout with the
  difference highlighted.

### 6.5 Report page
Rebuild the report as a real React page using the same data the backend uses (add a JSON
endpoint such as `GET /api/report/data` if one does not exist; keep the existing HTML endpoint working).
- An A4-proportioned "paper" layout centred on a grey background, with a toolbar on top:
  language, download HTML, print / save as PDF.
- Content: title, locality, governorate, date. A sample-data banner when it applies. A row of stat
  cards (population and type, change %, counts and per-1,000 rates by type, health gap %). A live
  interactive map (non-draggable) with the gap and facilities. The population chart.
  Up to 3 preliminary recommendations, each tied to its figure. A facilities summary by type (counts),
  with the full list collapsed or on a second page. The "Data sources and limitations" box.
- **Print CSS:** `@page A4`, hide the toolbar and app chrome, avoid breaking cards across pages,
  keep the map and chart readable in print. The one-page summary must fit on page 1.
- Empty state when there is no report yet: explain how to make one, with a button.

### 6.6 Documents page
- Cards or a table of indexed documents: title, issuer, year, type badge, scope, page count, link.
- The indexing report: flagged scanned pages and skipped files, as warning badges.
- A search box that calls the existing search through the agent, or a direct endpoint if you add one,
  showing passages with title, page and article.
- An empty state explaining how to add PDFs (`docs_server/documents/` + `catalogue.csv`).

### 6.7 System states (all pages)
- Loading skeletons for meta, state and documents.
- Error boundaries per region (map, chat, results), so one failure does not blank the app.
- Toasts for transient events (area changed, report ready, CSV downloaded).
- A clear banner when the backend or database is unreachable (503), with a retry button.
- Rate-limit (429) and fallback-model notices shown in the chat as callouts.

---

## 7. RTL and internationalisation

- Put every user-facing string in `frontend/src/i18n.ts` (or split it into `locales/ar.ts` and
  `locales/en.ts`). No hard-coded strings in components.
- Set `dir` and `lang` on `<html>` when the language changes. Use logical CSS properties only.
- Mirror direction-dependent icons (arrows, chevrons, drawer handles) in RTL. Do not mirror the map,
  charts' time axes, or numbers.
- Charts: in Arabic, keep time axes reading left-to-right (2017 → 2026) but use Arabic labels.
- Test every page in both languages at 1440 px, 1280 px, 768 px and 390 px wide.

---

## 8. Accessibility and quality

- Keyboard navigation for everything (composer, chips, table, dialogs, layer control). Visible focus rings.
- ARIA labels on icon buttons, `aria-live="polite"` for new answers and status messages.
- Respect `prefers-reduced-motion`.
- Colour is never the only signal: facility types also differ by icon shape.
- Performance: lazy-load the report and documents pages, memoise heavy map layers, and keep the
  initial JS bundle reasonable (report the size after `vite build`).
- TypeScript strict mode, no `any` in new code, ESLint with the React hooks rules.

---

## 9. Structure (suggested)

```
frontend/src/
  app/            App shell, router (react-router or a simple state switch), providers
  api/            api client (keep X-Session-Id handling), TanStack Query hooks
  components/ui/  shadcn/ui primitives you actually use
  features/
    chat/         ChatPanel, MessageList, Message, Composer, Citations, ToolTimeline, ExampleQuestions
    map/          MapView, LayerControl, FacilityMarker, StudyAreaLayer, GapLayer, DrawControls
    study-area/   StudyAreaPanel
    results/      ResultsDrawer, FacilitiesTable, StatsPanel, ChartPanel, ComparisonPanel
    report/       ReportPage, ReportPaper, print.css
    documents/    DocumentsPage, PassageSheet
    system/       StatusIndicator, SampleBadge, ErrorStates, Toasts
  i18n/           ar.ts, en.ts, useT()
  lib/            formatters (numbers, distances, dunams), stripCitationMarkers, colours
  types.ts
```

---

## 10. Phases (stop and report after each)

| Phase | Deliverable | Done when |
|---|---|---|
| 1. Plan | Component tree, libraries, backend changes (if any), screenshots of the current UI | I approve the plan |
| 2. Foundation | Tailwind + shadcn/ui set up, fonts, design tokens, i18n structure, app shell with top bar, page switching, language toggle, status indicator, sample badge | Both languages render the shell correctly at all four widths |
| 3. Chat + study area | Chat panel, composer, example questions, message rendering with marker stripping, citations sheet, tool timeline, notices, follow-up chips, study-area panel | The demo questions work from the new chat |
| 4. Map + results | New map with custom markers, clustering, layer/legend control, basemaps, linking, results drawer with table, stats, chart, comparison | Map ↔ table linking works; CSV export opens correctly in Excel with Arabic |
| 5. Report + documents | React report page with print CSS, documents page, optional streaming of tool calls (only if simple; propose it first) | The Ramallah report prints on A4 with the summary on page 1 |
| 6. Polish + tests | Loading/empty/error states everywhere, accessibility pass, optional dark theme, Vitest tests for formatters, marker stripping, i18n and key components, one Playwright smoke test of the demo scenario | `npm run build` succeeds, tests pass, `docker compose up --build` serves the new UI |

---

## 11. Acceptance: the demo scenario must work end to end, in Arabic and English

1. Ask «أعطني تقريراً عن رام الله، وحدد المناطق التي تبعد أكثر من كيلومتر عن أقرب مركز صحي».
   See a short answer with key-figure chips, mapped health facilities, green served areas and red gaps,
   the facilities table, the 2026 projected population with source, and no raw `【…】` markers.
2. Type «غيّر المسافة إلى 800 متر» (or click the suggestion chip). The gap updates without asking for the place.
3. Type «قارن مع البيرة». Get the comparison panel and chart.
4. Ask «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟». Get an answer with citation chips; open the cited page.
5. Open the report. It looks professional on screen and prints on A4.
6. Stop the OSM server (set `"enabled": false` in `mcp_servers.json` and restart). The app shows a clear
   "OpenStreetMap source unavailable" message, and statistics questions still work.

---

## 12. Do not

- Do not change the agent, MCP servers, prompts or geometry logic, except small backward-compatible
  API additions you listed in the plan and I approved.
- Do not remove the sample-data warnings, the OSM attribution, the citations or the tool log.
- Do not add external services that need API keys, analytics or tracking.
- Do not load fonts, map libraries or icons from CDNs at runtime if an npm package exists
  (map tiles from OSM are fine).
- Do not hard-code text in components; all text goes through i18n.
- Do not write long, abstract code. Three students must be able to explain every component.
