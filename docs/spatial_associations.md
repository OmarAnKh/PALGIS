# Spatial association analysis

The **Associations / قواعد الارتباط** page discovers categories of mapped OSM
services and businesses that occur in the same geographic cells. An optional
target category enables candidate-area exploration. Hairdressers are one example;
the analysis supports every category in `geo/business_categories.py`.

## Run

```powershell
docker compose up --build -d
docker compose exec app python -m scripts.load_businesses
```

The importer reuses the Geofabrik extract in `cache/geofabrik/` (downloads it when
needed), extracts all categories, removes duplicate mapped facilities using the
existing name/proximity and point/area checks (30 m for equal names), clips to the
project's Palestine coverage, and commits one complete snapshot. Interrupted
imports leave the previous database snapshot usable. Run one importer at a time;
an interrupted import may leave `cache/geofabrik/business-import.lock`, which can
be removed after confirming no importer is running. `--force` downloads a new extract.
Do not run `scripts.load_osm` concurrently: osmium intermediate files are shared.

Select a locality or draw a polygon on the Assistant map, then open **Associations**.
Choose categories and a cell width; optionally choose a target. Click **Analyze
associations**, then select a rule to inspect its evidence on the map. CSV exports
contain all displayed rules and their raw metrics. No Groq key is needed for this
page. Chat can call `spatial_associations` using the same engine and link to the
full map, but requires the usual Groq configuration.

The GeoMOLG master-plan GeoPackage is not required.

## Where the rules come from (since 2026-12-22)

- Rules are **learned from the big West Bank cities only** and then **applied** to the selected area.
  A village has too few mapped businesses (Beit Iba: 3 pharmacies), so no rule could reach 5 cells there.
- Big city = PCBS 2026 projected population ≥ 40,000, in the West Bank, with a real OSM outline
  (not the 2 km circle). Gaza is left out: its OSM data may not show the destruction since October 2023.
  Today: Hebron, Nablus, Tulkarm, Qalqiliya, Jenin, Al-Bireh, Dura, Ramallah (Yatta and Adh Dhahiriya have no outline).
- Their grid cells are stored per snapshot, cell size and shift (`city_baskets`, `scripts/build_city_rules.py`;
  `load_businesses` runs it). Cells shared by Ramallah and Al-Bireh count once. Rules are mined from them on each request.
- Default support is 2% of the pooled cells (≥ 16 cells at 500 m, 804 cells in all).
- The selected area only gives the candidate cells (cells matching a rule without the target) and the competitors.
- `rule_source="local"` (rules from the area itself) is kept for the west/east holdout audit only.

## Method and denominator

- PostGIS projects geometries to EPSG:32636. Grid widths are 250, 500 or 1,000 m.
- Grid origin is fixed at (0, 0) in that CRS. A half-cell offset supports a simple
  sensitivity check. Coordinates are snapped to 1 mm to prevent numerical slivers.
- The selected area is clipped to snapshot coverage. Every positive-area grid
  intersection, including empty and partially clipped edge cells, is a transaction.
  Small edge cells have less exposure; inspect sensitivity to size and offset.
- A category appears once in each basket regardless of object count. Points on
  cell boundaries prefer their half-open cell; points on an outer boundary fall
  back to one touching eligible cell. Each mapped point is assigned once.
- Apriori mines itemsets of up to three categories and emits rules with one
  consequent. Counts must meet both minimum support and minimum supporting count.
- Support = joint cells / all eligible cells. Confidence = joint cells /
  antecedent cells. Lift = confidence / consequent frequency across all cells.
  Leverage is also returned in the API. Defaults: 5% support, 60% confidence,
  1.1 lift and at least 5 joint cells. These are exploratory settings, not calibrated
  acceptance criteria. Fewer than 20 cells returns `insufficient_data`.
- Analyses are limited to 250 km² and at most 5,000 estimated grid cells, with a
  45-second SQL timeout. Larger regions should be studied in smaller areas.

In target mode only rules ending in the selected category are displayed. A candidate
matches at least one antecedent with lift greater than one and has no mapped target in its cell. Selecting a
rule highlights its matching candidates. The tooltip reports straight-line distance
from the **cell polygon** to the nearest mapped target anywhere in snapshot coverage,
including across the study boundary. Distance zero can occur at a shared edge.
This is an evidence layer, not a suitability score or a ranking of vacant properties.

## Data and limitations

`business_snapshots` records import/download times, source URL, category catalog
version and coverage; `business_points` retains canonical OSM type/ID, category,
original tags, names and representative points. Area objects use the existing
importer's bounding-box center. A single repeatable-read transaction keeps each
analysis consistent during a snapshot refresh. These tables are independent of
the transient OSM request caches and the database seed.

Download time is **not** an object's survey date. OSM mapping is incomplete and
uneven; no mapped shop does not prove absence. `shop=hairdresser` includes salons
and is not a reliable male-barber-only category. Urban density, grid placement,
partial boundary cells and spatial dependence can influence results. Gaza data
may not represent current conditions. Association does not establish causation,
customer demand, premises availability or profitability.

## Site finder (ranking areas for a new business)

The chat tool `site_finder` turns the rules into a ranked shortlist; decisions and formulas are in
[site_selection_plan.md](site_selection_plan.md), code in `geo/site_selection.py`.

- Rules are mined with the business as target, at 500 m (retried at 1,000 m when no rule exists). A cell is listed
  only if a target rule matches it and the target is not mapped in it.
- Five criteria, each 0–1: **rules** (confidence of the best matching rule), **competition** (distance from the cell
  centre to the nearest mapped competitor, full at 1 km), **roads** (distance to the nearest trunk / primary /
  secondary / tertiary road, 0 at 1 km), **zoning** (GeoMOLG master plan, local snapshot when closed: commercial 1,
  dense housing 0.5, low-density housing / industry 0.25, other 0; streets left out), **buildings** (footprint share
  relative to the densest eligible cell).
- Weighted sum (presets per business, sliders in the app), top 10 cells that do not touch, High / Medium / Low label.
- A criterion with data for fewer than half of the cells is dropped and named; a single cell without data counts 0.5
  and shows "?".
- Pilot (2026-12-19): Ramallah cafés 24 eligible cells, no criterion dropped, ~10 s (6 s of it the GeoMOLG download);
  Ramallah hairdressers needed 1 km cells and all labels were Low; Gaza City dropped zoning and buildings; Birzeit was
  too small for rules.

## Evaluation

```powershell
docker compose exec app python -m scripts.evaluate_associations --locality-key 301810 --target hairdressers
docker compose exec app pytest geo/tests/test_association.py geo/tests/test_association_postgis.py agent/tests/test_association_tool.py
docker compose exec app python -m scripts.run_eval --only AS1 AS2 --output cache/associations_tool_eval.csv
```

The audit prints counts, rules and candidates for three cell widths and two offsets.
Its exploratory evaluation learns rules in western columns and tests mapped target
presence in eastern columns, excluding two columns between the sets. It reports
precision/recall and compares against non-target category richness for the same
number of predictions. Target occurrence is never included in baseline features.
Small areas or holdouts with no mapped target return insufficient data. A single
split is diagnostic, not proof of generalization; multiple geographic pilots and
field verification are needed before claiming useful business recommendations.

Tests use hand-counted baskets, synthetic PostGIS records rolled back after each
test, API/session checks and a fake analysis result for the chat tool.

## Initial implementation check (2026-12-17)

The refreshed snapshot contains 203 mapped hairdresser/salon objects in project
coverage. A real HTTP check on the cached Ramallah boundary returned 134 cells and
229 rules across all 12 categories at 500 m. With hairdressers as target at 1 km,
it returned 45 cells, 27 rules and 11 candidate cells across those rules. Candidates
are the union across qualifying rules; the UI shows the selected rule's subset.
The smaller grids did not yield hairdresser rules at the default thresholds in
the initial pilot. The 1 km holdout had too few training cells for evaluation.
These observations show sensitivity to scale, not established recommendation quality.

The complete offline suite passed (136 tests), as did the React production build
and lint checks on changed TypeScript files. Repository-wide lint also reports an
existing `Sidebar.tsx` state-in-effect error and existing hook warnings. A visual
browser check could not run because the browser automation host was unavailable;
the served React bundle and real analysis HTTP responses were checked instead.
