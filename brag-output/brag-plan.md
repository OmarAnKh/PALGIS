# PalGIS Assistant — brag plan

**What it is:** an AI assistant that answers spatial planning questions about Ramallah and Al-Bireh, in Arabic or English, with a map, a number and a source.
**For:** municipal planners who don't have GIS skills or the time for a full analysis.
**What sets it apart:** the LLM never computes a number — PostGIS and pgRouting do — and every rule it quotes is cited to the regulation page.
**Most impressive claim:** one Arabic sentence → "12.8% of Ramallah is more than 1 km from a mapped health centre" (2,867.8 dunams), the same figure checked in QGIS.
**Visual hook:** the real street network of Ramallah & Al-Bireh (from the project's own OSM seed) drawing itself in.
**Share caption:** see `share-copy.txt`.

**Angle:** "Ask the city." A city answers back with a map, a number and a citation.
**Tone:** default — punchy and clean, light-on-dark brand blue (#1f5fbf / #143766), IBM Plex Sans Arabic + Noto Kufi Arabic (the app's own fonts and colours, logo from `Logo.tsx`).
**Format:** 1920×1080, 30 fps, 24 s (v2: report scene added). **Music:** 120 BPM (1 beat = 0.5 s), A minor; every cut on a beat.

All map shapes are the real data: Ramallah/Al-Bireh boundaries, roads, buildings and 138 health facilities from `db/seed`, gap computed the same way the app does (1 km buffers, UTM 36N) → 2,867.8 dunams / 12.8%. Answers and citations are copied from `tests/results.csv`. No keys, hosts or personal data shown.

| # | Time | Beat | Scene |
|---|---|---|---|
| 1 Hook | 0–3 s | 0–6 | Navy screen; real streets draw themselves in, buildings fade up. "Ask your city a question." |
| 2 Reveal | 3–6 s | 6–12 | Logo pops on the downbeat (drums enter). "PalGIS Assistant" · "Spatial answers. Arabic or English." |
| 3 Gaps | 6–11 s | 12–22 | App frame. Arabic question types into the chat; tool chips `set_study_area → coverage_gap`; health pins pop, gap areas fill red; stat card **12.8%** of Ramallah > 1 km from a health centre. |
| 4 Route | 11–14 s | 22–28 | Map zooms to Al-Manara; fastest driving route draws to Al-Bireh municipality. **0.97 km · ≈1.4 min** (estimated, no traffic). |
| 5 Rules | 14–17 s | 28–34 | Setbacks for Residential A: **5 m / 5 m / 4 m**, citation chip «نظام الأبنية والتنظيم رقم (6) لسنة 2011، ص 31». |
| 6 Report | 17–21 s | 34–42 | "Hand in the report." التقرير tab: the answer report for the coverage question (layout of `answer_report.py`: kicker, title, question box, summary, tiles 22,408.5 / 2,867.8 / 12.8, map, recommendations, method, sources, AI note) scrolls up; cursor clicks «طباعة / حفظ PDF» on the beat at 20.0 → "Saved as PDF" toast. AI-written title/summary/recommendations are illustrative, using only the app's own figures. |
| 7 Outro | 21–24 s | 42–48 | "Every figure traceable to its source." Logo + source chips OSM · PCBS · GeoMOLG · PostGIS. |
