# Spatial association analysis

The **Associations / قواعد الارتباط** page discovers categories of mapped OSM
services and businesses that are mapped near each other (inverse-distance weights). An optional
target category enables candidate-place exploration. Hairdressers are one example;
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
Choose categories and a neighbour radius; optionally choose a target. Click **Analyze
associations**, then select a rule to inspect its evidence on the map. CSV exports
contain all displayed rules and their raw metrics. No Groq key is needed for this
page. Chat can call `spatial_associations` using the same engine and link to the
full map, but requires the usual Groq configuration.

The GeoMOLG master-plan GeoPackage is not required.

## Where the rules come from (since 2026-12-22)

- Rules are **learned from the big West Bank cities only** and then **applied** to the selected area.
  A village has too few mapped businesses (Beit Iba: 3 pharmacies) to learn rules from.
- Big city = PCBS 2026 projected population ≥ 40,000, in the West Bank, with a real OSM outline
  (not the 2 km circle). Gaza is left out: its OSM data may not show the destruction since October 2023.
  Today: Hebron, Nablus, Tulkarm, Qalqiliya, Jenin, Al-Bireh, Dura, Ramallah (Yatta and Adh Dhahiriya have no outline).
- Their baskets (2,666 mapped businesses) and the shuffle results are stored once per snapshot
  (`city_idw_baskets`, `scripts/build_city_rules.py`, ~20 s; `load_businesses` runs it). A business inside both
  Ramallah and Al-Bireh counts once. Rules are mined from the stored baskets on each request.
- The selected area gives the candidate points, the competitors and `area_count` (businesses here with the rule).
- `rule_source="local"` (rules from the area itself) is kept for the west/east holdout audit only.

## Method: inverse-distance baskets (since 2026-12-24, replaced the grid)

- **One basket per mapped business.** Its own categories weigh 1. Every other category weighs
  `min(1, 50 m / d)`, d = distance to its NEAREST mapped point (other objects only), and 0 beyond the radius.
  So 50 m → 1, 100 m → 0.5, 250 m → 0.2, 500 m → 0.1. Radius 250, 500 (default) or 1,000 m.
- Distances in EPSG:32636 (`ST_DWithin` on the metric index). Neighbours are looked up in the whole snapshot, also
  across the study boundary. One OSM object with two categories is one basket.
- **Weighted Apriori.** The weight of an itemset in a basket = the smallest weight of its members (so a set is never
  heavier than any of its parts; pruning stays valid). Weighted support = sum of weights / all baskets.
  Weighted confidence = weight of the whole rule / weight of the antecedent. Lift = confidence / consequent support.
  `count` = baskets where every member is present (weight > 0); minimum count 5.
- Defaults: support 1%, confidence 30%, lift 1.0, count 5, at most three categories per set.
- **Chance test (per rule).** Dense city centres have every category near every business, so most rules have a
  lift above 1 by chance. We keep the locations, shuffle the categories among the businesses of each city
  20 times, and store each rule's mean and highest lift in the shuffles. A rule is kept only if its real lift is
  above the highest shuffled lift. `times_chance` = real lift ÷ mean shuffled lift.
- **Candidates (target mode).** Sample points every 100 m in the study area (spacing widened to keep ≤ 4,000).
  Each point gets its IDW basket; it is a candidate when a rule for the target matches (`strength` = rule confidence ×
  antecedent weight) and no target is mapped within 100 m. The map shows the selected rule's candidates.
- Analyses are limited to 250 km² with a 45-second SQL timeout. Fewer than 20 businesses returns
  `insufficient_data` (local rules only).

## Calibration with shuffled data (`scripts/calibrate_associations.py`)

`docs/association_calibration.csv` compares, for each radius and threshold set, the number of real rules with the
same number in 20 shuffles (locations kept, categories shuffled). Main finding: **global thresholds cannot tell real
patterns from chance**. At 500 m, confidence 60%, lift 1.1: 528 real rules vs 582 on average shuffled. At lift 2:
294 real vs 264 shuffled (highest 292). That is why each rule now faces its own chance test.
Rules that pass the test: 193 of 689 at 250 m, 342 of 776 at 500 m, 376 of 786 at 1 km (2026-12-24 snapshot).
The best rules are only 1.04–1.08 × chance; mapped businesses in big cities sit close together whatever they are.

## Data and limitations

`business_snapshots` records import/download times, source URL, category catalog
version and coverage; `business_points` retains canonical OSM type/ID, category,
original tags, names and representative points. Area objects use the existing
importer's bounding-box center. A single repeatable-read transaction keeps each
analysis consistent during a snapshot refresh. These tables are independent of
the transient OSM request caches and the database seed.

Download time is **not** an object's survey date. OSM mapping is incomplete and
uneven; no mapped shop does not prove absence. `shop=hairdresser` includes salons
and is not a reliable male-barber-only category. Urban density, the radius
and spatial dependence can influence results. Gaza data
may not represent current conditions. Association does not establish causation,
customer demand, premises availability or profitability.

## Site finder (ranking places for a new business)

The chat tool `site_finder` turns the rules into a ranked shortlist; decisions and formulas are in
[site_selection_plan.md](site_selection_plan.md), code in `geo/site_selection.py`.

- Rules for the business at 500 m (retried at 1,000 m when no rule exists). A sample point is eligible when a target
  rule matches it and no target is mapped within 100 m.
- Five criteria, each 0–1: **rules** (strength of the best matching rule ÷ the strongest), **competition**
  (distance to the nearest mapped competitor, full at 1 km), **roads** (distance to the nearest trunk / primary /
  secondary / tertiary road, 0 at 1 km), **zoning** (GeoMOLG master plan in a 100 m circle, local snapshot when
  closed), **buildings** (footprint share of the 100 m circle ÷ the densest eligible point; 0 when none).
- Weighted sum (presets per business, sliders in the app), top 10 points at least 500 m apart, High / Medium / Low.
- Pilot (2026-12-24): Ramallah cafés 16 s, Beit Iba pharmacies 6.5 s, Nablus 15.7 s, Gaza 3.2 s. Most labels are
  Low or Medium because the best rules are weak (see the calibration above).

## Evaluation

```powershell
docker compose exec app python -m scripts.evaluate_associations --locality-key 301810 --target hairdressers
docker compose exec app pytest geo/tests/test_association.py geo/tests/test_association_postgis.py agent/tests/test_association_tool.py
docker compose exec app python -m scripts.run_eval --only AS1 AS2 --output cache/associations_tool_eval.csv
```

The audit prints counts and rules for the three radii, with rules mined from the area itself.
Its exploratory evaluation learns rules from the western 70% of the businesses and tests mapped target
presence (within the radius) in the east, with a gap of two radii between the sets. It reports
precision/recall and compares against non-target category richness for the same
number of predictions. Target occurrence is never included in baseline features.
Small areas or holdouts with no mapped target return insufficient data. A single
split is diagnostic, not proof of generalization; multiple geographic pilots and
field verification are needed before claiming useful business recommendations.

Tests use hand-counted baskets, synthetic PostGIS records rolled back after each
test, API/session checks and a fake analysis result for the chat tool.

## Initial implementation check (2026-12-17, grid version, kept for the record)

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
