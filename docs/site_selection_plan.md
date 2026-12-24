# Site finder — design plan

**Status:** agreed in an interview with the user on 2026-12-19; implemented the same day. Changes found while
building: master-plan streets / paths / parking are left out of the zone value (they are drawn as their own strips
and hid the zone along them); population is not sent to the model at all (it kept calling it part of the score);
zone polygons are repaired after projecting and intersected on a 1 cm grid (GEOS topology errors).
**Goal:** turn the spatial association rules into a decision support tool. An entrepreneur asks where to open a
business. The tool gives a ranked shortlist of areas, based on the rules extracted from the data plus other criteria.
It builds on `geo/association.py` (see [spatial_associations.md](spatial_associations.md)).

## 1. Decisions

| Topic | Decision |
|---|---|
| User | An entrepreneur who wants to open one business (e.g. a café). |
| Output | A ranked list of the **top 10** grid cells, each with a score, an evidence label and a plain "why". |
| Search area | One locality or a drawn polygon (the current study area). The engine limits stay (≤ 250 km², ≤ 5,000 cells). |
| Score | Rule evidence + other criteria in a weighted sum (multi-criteria). |
| Rules needed | **Yes.** A cell is listed only if at least one rule for the target matches it. The other criteria put those cells in order. |
| Rule score | Confidence of the strongest matching rule (lift > 1, all antecedents in the cell, target not in the cell). |
| Competition | Cells that already have the target are excluded. Other cells lose points near a competitor; the penalty fades with distance. |
| Cell size | 500 m first. If the target has no rules, retry at 1,000 m and say so. Still none: explain, do not rank. |
| Spacing | Listed cells may not touch: skip a cell when \|Δi\| ≤ 1 and \|Δj\| ≤ 1 from a chosen one (cell id = `i:j`). |
| Missing data | Criterion with no data for the whole area, a GeoMOLG download cut short, or data for < 50% of cells: dropped, its weight shared among the others, said in the result. A single cell without data: neutral value 0.5, flagged in its "why". |
| Population | Context only, shown in the panel and the report (pre-war projection in Gaza). Not scored: all cells of one locality share one figure. Not sent to the model: it kept calling it part of the score. |
| Weights | A preset per business type + sliders. Moving a slider re-ranks on the server, with no LLM call. |
| Reliability | Label per result: High / Medium / Low evidence. Fixed limits text always shown. |
| Where | A chat tool + the results panel under the chat (table + sliders) + the map + the printable answer report. The Associations page stays as the rule explorer. |
| Caching | Never answer-cached (like `spatial_associations`). Bump `answer_cache.CACHE_VERSION`. |

## 2. Criteria (each scaled 0–1, all measured in PostGIS, EPSG:32636)

| Key | Criterion | Value | Data |
|---|---|---|---|
| `rules` | Rule evidence | confidence of the best matching rule | `business_points` snapshot (Apriori, as today) |
| `competition` | Distance to competitors | `min(d / 1000 m, 1)`, d = cell **centre** to nearest mapped target (anywhere in coverage) | `business_points` |
| `roads` | Road access | `1 − min(d / 1000 m, 1)`, d = cell centre to nearest main road (trunk, primary, secondary, tertiary) | `roads` (national download from `load_osm`) |
| `zoning` | Master-plan zone | area-weighted zone class value in the cell (table below) | GeoMOLG `landuse` via `geomolg.features_in_box` (falls back to the `master_plan` snapshot itself) |
| `buildings` | Building density | building footprint share of the cell ÷ the highest share in the area | `buildings` already in PostGIS only (no Overpass download from this tool) |

Competition distance is from the cell centre, not the polygon: `nearest_target_m` (polygon) gives ~0 for an edge
cell next to a competitor.

### Zoning classes (by keyword over the 200 real `LandUse_Arabic` values)

| Value | Zones (keywords) |
|---|---|
| 1.0 | تجاري (all commercial: طولي، محلي، مركز تجاري…), معارض تجارية, منطقة مكاتب, ادارية, متعدد الاستعمال / متعددة الاستعمالات, واجهات تجارية, نشاطات تجارية, مركز المدينة, مركز خدمات, البلدة القديمة, مرافق سياحية |
| 0.5 | سكن أ, سكن ب, عمارات سكنية, سكن شعبي, سكن قائم, مباني سكنية, ابنية سكنية عالية |
| 0.25 | سكن ج, سكن د, سكن فلل, سكن ريفي, سكن زراعي, other سكن, صناعي / صناعات خفيفة |
| 0 | شارع / طريق / درج / مواقف, حديقة / خضراء / حزام اخضر / ملعب / ساحة, مقابر, اثار / اثرية / مباني تاريخية, زراعي / زراعية / مزارع, واد / وادي / عيون / ينابيع, محميات / غابات / احراش, مباني عامة, ممنوع البناء, anything else |

A cell outside any approved master plan gets the neutral 0.5 (flagged). Gaza: no GeoMOLG data, so zoning is dropped.
The mapping lives in one small table in code, with both languages for the class names.

## 3. Weight presets (rules / competition / roads / zoning / buildings, in %)

| Business | Preset | Why |
|---|---|---|
| Default (all others) | 30 / 20 / 20 / 15 / 15 | Balanced |
| Cafés, restaurants | 25 / 10 / 25 / 20 / 20 | They tend to cluster: competition matters less |
| Clothing shops | 25 / 5 / 25 / 30 / 15 | Shopping streets: zoning and roads matter most |
| Pharmacies | 25 / 30 / 15 / 15 / 15 | Spacing from other pharmacies matters |
| Convenience shops, bakeries | 25 / 25 / 10 / 10 / 30 | Close to homes |
| Supermarkets | 25 / 20 / 25 / 15 / 15 | Car access |
| Banks | 25 / 15 / 25 / 25 / 10 | Central, commercial zones |
| Hairdressers | 30 / 20 / 15 / 15 / 20 | Near homes, rules matter |

Presets are starting points, stated as such in the UI; the user changes them with sliders.

## 4. Evidence label (re-tuned 2026-12-24 for the IDW rules)

- **High:** best rule ≥ 1.15 × chance, its antecedent weight ≥ 0.3 (categories within about 170 m), no criterion
  missing (neutral or dropped).
- **Low:** < 1.06 × chance, or antecedent weight < 0.14 (farther than about 360 m), or 2+ criteria missing.
- **Medium:** everything else.
- Why: over the eligible points of 7 pilot places the quartiles were 1.06 / 1.08 / 1.19 (× chance) and
  0.14 / 0.22 / 0.37 (antecedent weight): Low ≈ bottom quarter, High ≈ the top. Most places end Low or Medium,
  because the best city rules are only a little above chance.
- (2026-12-22 grid version: confidence ≥ 0.80 and ≥ 30 joint city cells for High.)

## 5. Flow

1. Chat: «أين أفتح مقهى في رام الله؟» → the model calls `set_study_area`, then the new tool `site_finder(target)`.
2. `site_finder` runs `association.analyze` (500 m, retry 1,000 m), computes the criteria per cell once in PostGIS,
   then `rank(cells, weights)`: weighted sum (weights renormalised over available criteria), rule filter,
   spacing, top 10, labels. Result → `S.view["site"]` (all scored cells + ranking) and a short JSON to the model.
3. The answer names the top areas with their figures (from the tool only, golden rule 2) and the limits.
4. Results panel: ranked table + preset menu + sliders. A slider change calls `POST /api/site/rerank`
   (no database, no LLM). It updates `S.view` and that answer's report snapshot. The panel then notes that the chat
   text used the preset weights.
5. Map: the ranked cells with their rank number; competitors and the study area.
6. Answer report: a "Site selection" section (top 10 table, criteria, final weights, rules used, dropped criteria,
   limits). The AI report text gets the table as input.

## 6. Files

| File | Change |
|---|---|
| `geo/site_selection.py` (new) | Criteria SQL per cell, zoning classes, presets, pure `rank()` + `label()` (no DB, easy to test) |
| `geo/association.py` | Return cell centres if needed; no change to rule mining |
| `agent/tools.py` | New `site_finder` tool (one call does it all) |
| `agent/prompts.py` | TOOL GUIDE line: best location for a business → `site_finder` |
| `agent/tool_reasons.py` | Step name + reason in both languages |
| `agent/answer_cache.py` | Never cache `site_finder`; bump `CACHE_VERSION` |
| `backend/main.py` | `POST /api/site/rerank` + snapshot update |
| `backend/answer_report.py`, `backend/ai_report.py` | Site-selection section + LABELS in both languages; table as AI input |
| `frontend/src/types.ts` | `View.site` |
| `frontend/src/components/DataPanel.tsx` (+ a small `features/site-finder/` component) | Ranked table, presets, sliders |
| `frontend/src/components/MapView.tsx` | `site` layer kind (ranked cells with numbers) |
| `frontend/src/i18n/ar.ts`, `en.ts` | All new texts in both |
| Tests | `geo/tests/test_site_selection.py` (hand-made cells: weights, renormalising, rule filter, spacing, labels, zoning classes); tool test with a fake analysis; API re-rank test; `tests/test_questions.csv` SF rows |
| Docs | `spatial_associations.md`, `reference.md` (tool count, endpoint), `system_design.md` (risks), `user_guide.md`, CLAUDE.md rule 7 scope line |

## 7. Limits (shown to the user)

Mapped OSM co-occurrence only: not demand, footfall, rent, premises availability or profit. OSM may be incomplete;
"no mapped café" does not mean none exists. Zoning shows what the master plan allows, not what is built. Results depend
on the cell size and grid placement. Gaza data may be out of date. A listed cell is an area to visit and check, not a
site to sign for.

## 8. Checks before done

`pytest`, `npm run build`, `npm run lint`, `scripts.run_eval` (target tool ≥ 85%), and a manual run on Ramallah
(cafés, hairdressers, pharmacies) with Docker running.

## Change 2026-12-22: rules from the big cities

- The rules are no longer mined from the study area. They come from the big West Bank cities
  (`geo/city_rules.py`, see `docs/spatial_associations.md`) and are applied to any study area.
- So a village (e.g. Beit Iba) now gets a ranking; before, it had too few mapped businesses for any rule.
- The 500 m → 1 km retry stays: it now means "the cities have no rule for this business at 500 m".
- Default support 2% of the pooled city cells. Panel, report and model say which cities taught the rules.

## Change 2026-12-24: inverse-distance points instead of grid cells

- Each mapped business is a basket of the categories within the radius, weighted `min(1, 50 m / d)`
  (see `docs/spatial_associations.md`). Rules must beat the same rule in 20 shuffles of the city data.
- Candidates are sample points every 100 m (≤ 4,000) with a matching rule and no target within 100 m.
- Rules criterion = strength (weighted confidence × antecedent weight) ÷ the strongest point. Zoning and buildings are
  measured in a 100 m circle around each point (zoning via a temporary indexed table: the direct join timed out).
  Buildings = 0 when buildings are loaded but none is in the circle.
- Spacing: listed points at least 500 m apart. Scored points stay on the server (`Session.site_points`) for re-ranking;
  the browser gets only the top 10.
- The 500 m → 1 km retry stays. Table columns: weighted confidence, × chance, rule within ~m (= 50 ÷ weight).
