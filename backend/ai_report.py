"""AI-written report text: Groq writes the narrative of an answer report (backend/answer_report.py).

What the model gets for one answer:
  - the QUESTION and the ANSWER the assistant gave,
  - the FACTS: every result the tools returned for it (tables, PCBS figures with source/year/type,
    document passages, route, tool steps), as compact JSON,
  - the MAP IMAGE of the report (a PNG) and a description of its legend.
What it returns (JSON): title, executive summary, key findings, what the map shows, up to 3
preliminary recommendations and data notes. The map, tables, citations and sources of the report are
still drawn from the data, not written by the model.

Golden rule 2 (the LLM never computes numbers): the prompt allows only numbers that are in the
inputs, and check_numbers() then REMOVES every sentence that contains a number not found in them.

The map image needs a vision model (GROQ_REPORT_MODEL, default qwen/qwen3.8-27b). If it fails, the
text model (GROQ_MODEL) writes the report without the image. If both fail, write_report() returns
{"status": "unavailable"} and the report shows the data only (golden rule 10: never crash).
"""
import json
import os
import re

import groq

from backend import answer_report

REPORT_MODEL = os.getenv("GROQ_REPORT_MODEL", "qwen/qwen3.8-27b")   # must accept images
TIMEOUT_S = 45            # per model call
MAX_OUTPUT_TOKENS = 1500  # the JSON text is usually 600-1,000 tokens
MAX_ROWS = 30             # table rows sent to the model (the full table is in the report)
PASSAGE_WORDS = 120       # words of each cited passage sent to the model
LANGUAGE_NAMES = {"ar": "Arabic (clear Modern Standard Arabic)", "en": "English"}

REPORT_SYSTEM_PROMPT = """You write the narrative part of a one-page decision-support report for PalGIS
Assistant, a tool that answers planning questions about Palestinian localities in the West Bank and the
Gaza Strip. The readers are municipal planners and decision makers who are not GIS experts. The report is
printed and shared, so it must be accurate, neutral and traceable to its data.

YOU RECEIVE
- QUESTION: what the user asked.
- ANSWER: the short answer PalGIS Assistant gave, written from the tool results.
- FACTS: JSON with every result the tools returned (tables, PCBS figures with source, year and type,
  document passages, route, tool steps). FACTS are the ONLY source of numbers.
- MAP IMAGE (when attached): the map of this result; MAP LEGEND says what its colours mean.

LANGUAGE
- Write every text field in the REPORT LANGUAGE. Arabic means clear Modern Standard Arabic; English means
  plain English. Use place names as written in FACTS. Use Western digits (0-9).

NUMBERS (the most important rule)
- Use ONLY numbers that appear in FACTS, ANSWER or QUESTION, copied exactly as written there (same digits,
  same decimals). Never calculate, round, add, subtract, average, convert units, or compute differences,
  ratios or percentages. If a comparison needs a number that is not given, compare in words only
  ("higher", "lower", "about the same").
- Never read, count or estimate numbers from the map image.
- Give every figure its unit. Give every PCBS figure its year and type (census, projection, or
  governorate-level), for example "39,224 residents (PCBS projection, 2021)".
- Gaza Strip: if FACTS carry a note that PCBS figures are pre-war projections or that OpenStreetMap may not
  show the current situation, repeat it once in data_notes.

THE MAP IMAGE
- Use it only to describe the spatial pattern in words: where features are concentrated or sparse, where
  the red coverage-gap areas lie within the study area (for example the northern edge, the south-west,
  the centre), which parts look served, where a route runs. North is up.
- Describe only what is clearly visible. If the image shows only an overview of localities, say that in
  one sentence. Do not mention coordinates, image quality or the legend itself.

DATA RULES
- OpenStreetMap data are "mapped" features: say "mapped facilities", "mapped buildings", "mapped roads"
  (Arabic: «المرافق المسجّلة على الخريطة»، «المباني المسجّلة على الخريطة»، «الطرق المسجّلة على الخريطة»),
  never "drawn" (مرسومة). OpenStreetMap may be incomplete: never say something does not exist; say it was
  not found among the mapped features.
- PCBS: census counts and projections are both OFFICIAL PCBS figures; a projection is an official
  estimate, not a count. Never call official PCBS figures unofficial. Only figures whose source contains
  "SAMPLE" are not official: then say clearly that they are SAMPLE figures, not official PCBS figures.
  If a PCBS figure covers the whole locality or governorate while the study area is a point or a drawn
  area, say so.
- Regulations and documents: state rules ONLY from FACTS.document_passages, and end each such statement
  with its citation, Arabic «(المصدر: [title_ar]، صفحة [page]، المادة [article])» or English
  "(Source: [title_en], page [page], article [article])" (omit the article if the passage has none).
  Never invent titles, pages or articles. ONLY when FACTS contain document_passages, add a data note
  that this is guidance only and that the official text and the competent authority must be consulted
  before any decision.
- Routes: driving times are ESTIMATES from typical speeds per road class, without traffic, traffic lights
  or checkpoints, and one-way streets are not considered. Say so in data_notes.
- If study_area.approximate is true, say that the boundary is approximate.
- If a tool step shows a source as unavailable, name that source in data_notes.
- Do not add knowledge that is not in the inputs (history, other places, national statistics, other data
  layers). Never mention parcels, neighbourhoods, walking or public transport.
- If ANSWER and FACTS disagree, follow FACTS.
- If there are no results (for example the ANSWER is an error message starting with ⚠️), write a
  one-sentence summary saying that no results are available, and leave the lists empty.

CONTENT
- title: specific and short (at most 12 words), naming the topic and the place.
- summary: 3 to 5 sentences: what was asked, the main result with its key figures, and what it means.
- key_findings: 3 to 6 items, most important first; one sentence each, with its main figure and source.
- map_reading: 2 to 4 sentences describing the spatial pattern on the map ("" if there is no image).
- recommendations: 0 to 3 PRELIMINARY suggestions for further review. Each one must name the specific
  figure from FACTS it is based on, and be phrased as a suggestion ("review…", "verify on the ground…"),
  never as a decision. Return [] if the data do not support any.
- data_notes: 2 to 5 short caveats that matter for THIS result and are supported by the inputs (sample
  data, completeness of mapped data, approximate boundary, estimated route time, governorate-level figure,
  unavailable source, guidance-only documents). No generic notes about coordinate systems, and no note
  about a kind of data this result did not use.
- Style: neutral, factual, third person. No marketing words, emojis, Markdown, HTML, numbering or bullet
  characters.

OUTPUT
Return ONLY one JSON object with exactly these keys:
{"title": string, "summary": string, "key_findings": [string], "map_reading": string,
 "recommendations": [string], "data_notes": [string]}"""

# What each map layer looks like in answer_report.map_image (so the model can read the picture)
LEGEND = {
    "area": "thick blue outline = the study area",
    "served": "light green fill = within the service distance of a mapped facility",
    "gap": "red fill = coverage gap (farther than the service distance)",
    "buffer": "purple dashed outline = the distance around the selected road",
    "buildings": "brown shapes = mapped buildings",
    "roads": "orange lines = mapped roads",
    "facilities": "dots = mapped facilities (blue schools, red health facilities, green pharmacies, "
                  "dark green parks and playgrounds)",
    "point": "yellow dot = the point chosen on the map",
    "population_change": "purple circles = localities, labelled with their population change in %",
    "route": "thick blue line = fastest driving route, green dot = start (A), red dot = end (B)",
    "site": "numbered squares = the ranked areas for opening the business (1 = best; green = high, amber = medium, "
            "grey = low evidence), small dark dots = mapped competitors",
}


# ------------------------------------------------------------------ 1. the facts sent to the model
def _short_rows(block: dict | None) -> dict | None:
    """A table or chart with at most MAX_ROWS rows (and how many there are in total)."""
    if not block:
        return None
    rows = block.get("rows") or []
    return {**block, "rows": rows[:MAX_ROWS], "total_rows": len(rows)}


def _locality_report_facts(r: dict | None) -> dict | None:
    """The figures of a locality report, without its map geometry and facility lists."""
    if not r:
        return None
    keys = ("name", "name_en", "boundary_source", "boundary_approximate", "population_series",
            "population_latest", "population_change", "facility_summary", "gap_summary", "osm_available",
            "recommendations")
    return {k: r.get(k) for k in keys}


def facts_for(snap: dict) -> dict:
    """Everything the tools returned for this answer, in a compact form for the model."""
    view, area = snap["view"], snap.get("study_area") or {}
    facts = {
        "study_area": {
            "kind": area.get("kind"), "name": area.get("name"), "name_en": area.get("name_en"),
            "governorate": (area.get("locality") or {}).get("governorate"),
            "radius_m": area.get("radius_m"), "boundary_source": area.get("source"),
            "approximate": area.get("approximate"),
            "approximate_boundary_note": "2 km circle around the PCBS locality centre"
            if area.get("approximate") else None,
        } if area else None,
        "results_table": _short_rows(view.get("table")),
        "chart": _short_rows(view.get("chart")),
        "pcbs_figures": [{**s, "sample": "SAMPLE" in str(s.get("source", ""))} for s in view.get("stats") or []],
        "document_passages": [
            {k: c.get(k) for k in ("title_ar", "title_en", "issuer", "year", "page", "article")}
            | {"text": " ".join(str(c.get("text", "")).split()[:PASSAGE_WORDS])}
            for c in view.get("citations") or []],
        "locality_report": _locality_report_facts(snap.get("locality_report")),
        "tool_steps": [{k: s.get(k) for k in ("server", "tool", "result")} for s in snap.get("tool_log", [])],
    }
    return {k: v for k, v in facts.items() if v}          # leave out empty parts


def legend_for(snap: dict) -> list[str]:
    """The legend lines of the layers this answer's map shows."""
    kinds = [layer["kind"] for layer in snap["view"].get("layers", [])]
    if snap.get("study_area") and "area" not in kinds:
        kinds.insert(0, "area")
    if not kinds:
        return ["blue dots = locality centres (an overview map: this answer drew nothing on the map)"]
    return [LEGEND[k] for k in dict.fromkeys(kinds) if k in LEGEND]   # each kind once, in order


def user_message(snap: dict, lang: str, facts: dict, with_image: bool) -> str:
    parts = [f"REPORT LANGUAGE: {LANGUAGE_NAMES[lang]}",
             f"QUESTION:\n{snap['question']}",
             f"ANSWER:\n{snap['answer']}",
             f"FACTS (JSON):\n{json.dumps(facts, ensure_ascii=False, default=str)}"]
    if with_image:
        parts.append("MAP LEGEND (the attached image):\n" + "\n".join(f"- {line}" for line in legend_for(snap)))
    else:
        parts.append("MAP: no image is attached; return \"\" for map_reading.")
    return "\n\n".join(parts)


# ------------------------------------------------------------------ 2. golden rule 2: check the numbers
# Arabic-Indic digits, Arabic decimal/thousands signs, and the narrow spaces some texts put inside
# numbers ("42 122") all become their Western form, so "42 122", "42,122" and "٤٢٬١٢٢" match
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬  ", "0123456789.,,,")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
ALWAYS_ALLOWED = {"1000"}   # "per 1,000 residents" (rates), "1 dunam = 1,000 m²"


def numbers_in(text: str) -> set[str]:
    """Every number in a text, written the same way: 47,021 -> 47021, ٢٠٢١ -> 2021, 12.50 -> 12.5."""
    found = set()
    for match in NUMBER.finditer(str(text).translate(ARABIC_DIGITS)):
        number = match.group().replace(",", "")
        if "." in number:
            number = number.rstrip("0").rstrip(".")
        found.add(number)
    return found


def check_numbers(sections: dict, allowed: set[str]) -> tuple[dict, int]:
    """Remove every sentence (or list item) that has a number not in `allowed`.
    Returns the cleaned sections and how many sentences were removed."""
    removed = 0

    def clean(text: str) -> str:
        nonlocal removed
        kept = []
        for sentence in re.split(r"(?<=[.!?؟])\s+", text.strip()):
            if numbers_in(sentence) <= allowed:
                kept.append(sentence)
            else:
                removed += 1
        return " ".join(kept)

    out = {}
    for key, value in sections.items():
        if isinstance(value, list):
            out[key] = [c for c in (clean(item) for item in value) if c]
        else:
            out[key] = clean(value)
    return out, removed


# ------------------------------------------------------------------ 3. ask Groq
def parse_sections(text: str) -> dict:
    """The model's JSON as the six report sections (missing parts become empty)."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip())   # in case it adds a code fence
    data = json.loads(text)

    def as_text(value) -> str:
        return str(value or "").strip()

    def as_list(value, most: int) -> list[str]:
        items = value if isinstance(value, list) else []
        return [as_text(item) for item in items if as_text(item)][:most]

    return {"title": as_text(data.get("title")), "summary": as_text(data.get("summary")),
            "key_findings": as_list(data.get("key_findings"), 6), "map_reading": as_text(data.get("map_reading")),
            "recommendations": as_list(data.get("recommendations"), 3),
            "data_notes": as_list(data.get("data_notes"), 5)}


def call_groq(api_key: str, model: str, user_text: str, image_url: str | None) -> str:
    """One request to Groq; returns the model's text (JSON). The image is sent only to vision models."""
    client = groq.Groq(api_key=api_key, timeout=TIMEOUT_S, max_retries=1)
    content = [{"type": "text", "text": user_text},
               {"type": "image_url", "image_url": {"url": image_url}}] if image_url else user_text
    response = client.chat.completions.create(
        model=model, temperature=0, max_tokens=MAX_OUTPUT_TOKENS, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": REPORT_SYSTEM_PROMPT}, {"role": "user", "content": content}])
    # in the server log, so the team can see the cost (Groq's free tier allows a few reports per minute)
    print(f"[ai_report] {model}: {response.usage.total_tokens} tokens")
    return response.choices[0].message.content or ""


def write_report(snap: dict, lang: str, api_key: str, text_model: str) -> dict:
    """The AI-written sections of this answer's report, in `lang`. Never raises:
    {"status": "ok", "model", "used_image", "removed", "title", "summary", ...}
    or {"status": "unavailable", "reason": "no_key" | "bad_key" | "rate_limit" | "error"}."""
    if not api_key:
        return {"status": "unavailable", "reason": "no_key"}
    facts = facts_for(snap)
    allowed = numbers_in(snap["question"]) | numbers_in(snap["answer"]) | ALWAYS_ALLOWED \
        | numbers_in(json.dumps(facts, ensure_ascii=False, default=str))
    image = answer_report.map_image(snap, lang)
    # first the vision model with the map image, then the text model without it
    attempts = [(REPORT_MODEL, image), (text_model, None)]
    reason = "error"
    for model, image_url in attempts:
        try:
            text = call_groq(api_key, model, user_message(snap, lang, facts, image_url is not None), image_url)
            sections, removed = check_numbers(parse_sections(text), allowed)
        except groq.AuthenticationError:
            return {"status": "unavailable", "reason": "bad_key"}
        except groq.RateLimitError as error:
            print(f"[ai_report] {model} rate limit: {str(error)[:200]}")
            reason = "rate_limit"
            continue
        except (groq.APIError, ValueError) as error:   # model gone, timeout, bad JSON…: try the next one
            print(f"[ai_report] {model} failed: {type(error).__name__}: {str(error)[:200]}")
            reason = "error"
            continue
        if not sections["summary"]:
            reason = "error"
            continue
        return {"status": "ok", "model": model, "used_image": image_url is not None, "removed": removed,
                **sections}
    return {"status": "unavailable", "reason": reason}
