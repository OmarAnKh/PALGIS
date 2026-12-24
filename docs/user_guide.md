# PalGIS Assistant – User guide

For planners and anyone using the app. No GIS knowledge is needed.
To install and start the app, see [setup_guide.md](setup_guide.md) (one command: `docker compose up --build`).

## 1. First steps

1. Open <http://localhost:8000>.
2. Choose the language with the **English / العربية** button at the top. It changes the interface, the answers and
   the reports. You can also simply ask in either language: the answer follows the language of the question.
3. Type a question in the chat box («اكتب سؤالك هنا…» / "Type your question here…") and press **Send / إرسال**.

Try: «كم عدد المدارس في نابلس؟» or "Show the areas in Ramallah more than 1 km from the nearest health centre".

## 2. The screen

| Part | What it does |
|---|---|
| **Study area** panel (منطقة الدراسة) | Search and choose a locality, set the radius around a clicked point, choose facility types for the map |
| **Map** (الخريطة) | Shows the study area, facilities, coverage gaps (red), buildings, roads and routes. A legend explains the colours |
| **Chat** (المحادثة) | Your questions and the answers, with sources and the steps taken |
| **Table and chart** | The numbers behind the answer; **⬇️ Download the table (CSV)** |
| **Pages**: Assistant · Associations · Report · Documents | The association-analysis page, the locality report page and the list of indexed regulations |
| **System status** dot | Green = all services running. Click it to see each data source and the language model |

## 3. Choosing where to ask about

You can name the place in the question («في جنين»), or set the study area on the map first:

| Study area | How |
|---|---|
| A locality | Name it in the question, or search for it in the Study area panel |
| A point with a radius | Click the map, then set the radius (50–5,000 m). Useful for "nearest" questions |
| Your own area | Use the drawing tools (top-left of the map) to draw a polygon or rectangle |
| Route points | Click **🧭 Route between two points**, click A then B, then **Find the fastest route** |

About two thirds of localities have no outline in OpenStreetMap. For them the study area is a **2 km circle around
the locality centre**, marked "approximate".

## 4. What you can ask

| Topic | Examples |
|---|---|
| Facilities (schools, health, pharmacies, parks) | «ما هي الصيدليات في البيرة؟» · "How many schools are in Tubas?" |
| Nearest facility | (click a point) «ما أقرب مركز صحي إلى هذه النقطة؟» |
| Coverage gaps / where to build | «حدد المناطق في الخليل التي تبعد أكثر من كيلومتر عن أقرب مركز صحي» · «أين أفضل مكان لبناء مدرسة في جنين؟» · then «غيّر المسافة إلى 800 متر» |
| Population (PCBS) | "Population of Bethlehem in 2026" · «كيف تغيّر عدد سكان نابلس بين 2017 و2026؟» |
| Comparisons and rates | «قارن عدد الصيدليات لكل 1000 نسمة بين رام الله ونابلس» |
| Buildings and roads | «كم عدد المباني في البيرة؟» · «كم مبنى يقع ضمن 100 م من شارع الإرسال؟» |
| Fastest route | "Fastest route from Nablus to Ramallah" · «أقصر وقت من هذه النقطة إلى أقرب مستشفى» |
| Rules and regulations | «ما هي نسبة البناء المسموحة في منطقة سكن ب؟» · "What are the parking requirements for a shop?" |
| Spatial associations (which services cluster together; areas for a new business) | «اكتشف الارتباطات المكانية بين المقاهي والصيدليات» · "Explore candidate areas for a hairdresser" — opens the **Associations** page |
| Report | «أعطني تقريراً عن قلقيلية» |

Follow-up questions work: the assistant remembers the last 4 questions and answers.
If a place name is ambiguous (two villages with the same name), the assistant asks which one you mean.

## 5. Reading an answer

- **The answer** gives the numbers with their units, year and source.
- **📚 Sources** (المصادر): for rules questions, the document title, page and article. Click to read the page.
- **How did we get this result?** (كيف حصلنا على هذه النتيجة؟): every step, its inputs, a short result, the time
  taken, and **Why?** (لماذا؟): the reason the step was needed.
- **⚡ Saved result** (نتيجة محفوظة): the same question, or one with the same meaning, was answered in the last 7 days,
  so the saved answer is shown at once. Click **Recompute** (إعادة الحساب) to work it out again with the latest data.
- **⏳ notice**: the main language model was busy, so a smaller backup model answered.

## 6. Reports

| Report | How to get it | Content |
|---|---|---|
| **Answer report** | The 📄 link under any answer: "Report of this answer (print or save)" | Question, AI-written summary and findings, map, table, chart, up to 3 recommendations, steps with reasons, sources, data notes |
| **Locality report** | Ask «أعطني تقريراً عن …», or click **📄 Report** in the Study area panel | Population trend, facility counts and rates, health coverage gap, map, chart, recommendations |

Use **🖨️ Print / save as PDF** on the report page. **✨ Rewrite with AI** writes a new text. Any number in the AI
text that does not come from the data is removed automatically.

## The Associations page

Open **Associations** at the top of the screen. This page finds categories of mapped services and businesses that
appear in the same places — and, if you choose a target, areas that match those patterns but have no such business yet.

1. On the Assistant map, choose a locality or draw an area (the page uses your current study area).
2. Open **Associations**. Choose at least two categories (schools, health, pharmacies, parks, hairdressers / salons,
   cafés, restaurants, supermarkets, convenience shops, bakeries, banks, clothing shops) and a neighbour radius (250, 500
   or 1,000 m: nearer businesses weigh more). To explore locations for a new business, also choose a **target** category.
3. Click **Analyze associations**. Select a rule to see where it holds on the map; **Export CSV** saves the rules.

Read the results as **evidence, not advice**: they show where mapped businesses occur together, not customer demand,
profitability or an available shop. OSM data is incomplete, so a missing business does not prove none exists;
hairdressers include salons; a candidate is an area to look into, not a ranked site. The method, the metrics
(support, confidence, lift) and an evaluation are in [spatial_associations.md](spatial_associations.md).
If the page says the business data must be imported, ask whoever set up the app to run the importer (see the
[setup guide](setup_guide.md)).

**Where should I open a business?** Ask in the chat, e.g. «أين أفضل مكان لفتح مقهى في رام الله؟» or "Where should I
open a pharmacy in Nablus?". The answer lists the best areas (numbered squares on the map, 1 = best) with a score out
of 100, an evidence label (High / Medium / Low) and the rule behind each. Under the answer, sliders set how much each
criterion counts (association rules, distance from competitors, a main road nearby, master-plan zoning, building
density); the list and the map update at once, and **Back to the preset** restores the suggested weights. The printable
report uses the weights shown. A listed area is a place to visit and check (premises, rent, licences), not a promise
of customers.

## 7. Good to know (limits)

- **"Mapped facilities"**: facilities come from OpenStreetMap. If something is not found, it may exist but not be
  mapped. Data in Gaza may not reflect the current situation.
- **Population** figures are PCBS projections (2017–2026); Gaza figures are pre-war projections. Census 2017
  details are available for Ramallah & Al-Bireh only.
- **Distances** for gaps and "nearest" are straight-line distances.
- **"Best place to build"** answers show the areas farthest from existing facilities (the coverage gap). They do
  not consider land use, slope, land price, ownership or zoning: use them as a first screening only.
- **Routes** are estimates by car: no traffic, no checkpoints or closures, one-way streets not considered.
  Routes between Gaza and the West Bank are not possible (the road networks are not connected).
- **Not covered**: East Jerusalem (J1), land parcels, walking or public-transport routes, neighbourhoods.
- **Official planning data** (master-plan zone and its building rules, Areas A/B/C, agricultural value, nature
  reserves, land cover, archaeological sites) come from GeoMOLG, the Ministry of Local Government's map service, for
  the West Bank. GeoMOLG closes to the public on some mornings; when it does, land-use (master-plan zone) answers
  still work from a local saved snapshot, marked «نسخة محلية محفوظة / local master-plan snapshot», while the other
  GeoMOLG layers say they are not available until the service reopens. Building counts come from OpenStreetMap, or
  from GeoMOLG when OpenStreetMap has none mapped there.
- If you see «⚠️ تم تجاوز حدّ الاستخدام لدى Groq» ("Groq usage limit reached"), wait a minute and ask again.
  Saved answers still work.

## 8. Problems

| You see | Do this |
|---|---|
| "The PalGIS server cannot be reached" | The app is not running: start it with `docker compose up` |
| "The spatial database is not available" | Start the database: `docker compose up -d db` |
| A data source shows "Error" in System status | Other features still work; tell the team (`scripts.check_servers`) |
| The map is grey | Map tiles need an internet connection |
| A wrong or old answer marked ⚡ | Click **Recompute** |
| Start over | **🗑️ Clear the conversation** |
