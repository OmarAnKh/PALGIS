"""Saved answers: the same question, or one with the same MEANING, is answered from PostGIS instead of
running the whole workflow again (shared by all users, kept 7 days).

How a question becomes a key:
1. meaning_of(): one small, fast Groq call (GROQ_CACHE_MODEL, default openai/gpt-oss-20b) turns the question
   (+ the last 2 turns, for follow-ups like «غيّر المسافة إلى 800 متر») into a fixed JSON form:
   task, what it asks (list / count / where to build ...), places, facility types, numbers, and whether it is about the map selection.
2. key_for(): our code makes that exact: place names -> PCBS codes (the same matching as find_locality),
   lists sorted, text normalized. The study area / clicked point / drawn area / route points A and B are
   part of the key whenever the answer can depend on them ("when unsure, include": a miss only costs
   time, a wrong hit would give a wrong answer). The reply language is part of the key too.
3. The key is the SHA-256 of that JSON. A hit needs the SAME key, the same data_version and an age under
   7 days. There is no "similar enough": «ضمن 500 م» and «ضمن 800 م» are different keys.

data_version() changes when the PCBS tables, the document catalogue, the system prompt, the tool list or
CACHE_VERSION change, so old answers are never served after the data or the logic changed.
Bump CACHE_VERSION when the SQL or the tools change in a way that changes answers.

Not saved: error answers (answers of the fallback model ARE saved), answers where a step said the source was unavailable / the name was ambiguous /
something is missing / no route, and answers that end with a question to the user.
If anything here fails (Groq rate limit, bad JSON, no database), the question is simply answered normally.
"""
import copy
import hashlib
import json
import os
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import groq

from agent.prompts import SYSTEM_PROMPT
from common.text import normalize
from geo import db

CACHE_VERSION = "9"   # 9: IDW point baskets + chance test instead of grid cells.
#                       8: smaller site_finder reply, re-tuned evidence labels.
#                       7: association rules learned from the big West Bank cities.
#                       6: site_finder (business location ranking); never answer-cached.
#                       5: spatial association tools; imported business snapshots are never answer-cached.
#                       4: GeoMOLG layers (landuse questions keyed by their text)
MAX_AGE_DAYS = 7
ROOT = Path(__file__).resolve().parent.parent
TASKS = ("association", "facilities", "nearest", "coverage_gap", "site_selection", "rates", "population", "population_change",
         "census", "enrolment", "built_up", "buildings_near_road", "route", "documents", "report", "landuse",
         "data_list", "other")
# WHAT the question asks about its task: «حدد صيدليات نابلس» (list) is not «كم صيدلية في نابلس» (count)
ASKS = ("list", "count", "where_to_build", "rate", "compare", "change", "value", "explain", "other")
# tasks whose answer depends on a point / area chosen on the map even when a place is named
MAP_TASKS = {"nearest", "buildings_near_road", "route", "landuse"}
# tasks that never depend on the map selection (rules documents, the list of data layers)
NO_AREA_TASKS = {"documents", "data_list"}
# tasks whose distance, when the question gives none, is the one used last in this session
LAST_DISTANCE_TASKS = {"coverage_gap", "report"}
# a step whose result starts with one of these makes the answer NOT worth saving
NOT_SAVED = ("source_unavailable", "ambiguous", "need_", "place_not_found", "no_route", "network_preparing",
             "error", "not_available")   # not_available: e.g. no GeoMOLG access yet (must not stick for 7 days)

MEANING_PROMPT = """You turn a question to a GIS assistant about Palestinian localities into a fixed JSON form,
used only to recognise questions that mean the same thing. Do not answer the question.
Return ONLY this JSON object:
{"task": one of %s,
 "asks": one of %s,
 "places": [cities, towns, villages, camps or governorates named in the question or, for a follow-up, in the
            previous turns; NOT zones like «سكن أ». Keep a place and its governorate as ONE string, as written:
            «الطيبة في جنين» -> ["الطيبة في جنين"], not ["الطيبة", "جنين"]],
 "facility_types": [any of "schools","health","pharmacies","parks"],
 "numbers": {"distance_m": .., "radius_m": .., "year": .., "from_year": .., "to_year": .., "school_year": "..",
             "count": ..}  (only the ones the question gives or clearly keeps from the previous turns),
 "uses_map": true if it is about "this point", "here", the clicked point, the drawn area, the route points
             set on the map, or the current study area without naming a place; else false,
 "route_to": "facility type or place name the route goes to, else empty"}
Task "association" = spatial co-occurrence rules or locations for businesses such as hairdressers, cafes or shops.
Task "site_selection" (asks "where_to_build") = the best place to build or open a NEW facility; "facilities" =
the existing mapped facilities (asks "list" to show them, "count" for how many). "documents" = building rules and
regulations (setbacks, building ratios, floors, licences, permitted uses, parking); "landuse" = official Ministry
of Local Government (GeoMOLG) land data: the master-plan zone of a place or the building rules of that zone, Areas
A/B/C, agricultural land value, nature reserves, land cover, archaeological sites; "data_list" = which data or
layers are available. Two questions that need DIFFERENT answers must differ in task or asks. Use "other" for
chit-chat, unclear questions, or none of the tasks.""" % (json.dumps(list(TASKS)), json.dumps(list(ASKS)))


# ------------------------------------------------------------------ 1. meaning
def meaning_of(question: str, history: list, area_line: str, api_key: str) -> dict | None:
    """The question's meaning as a dict, or None if the meaning call failed (then: no cache)."""
    turns = "\n".join(f"Q: {q}\nA: {a[:300]}" for q, a in history[-2:])
    try:
        client = groq.Groq(api_key=api_key, timeout=15, max_retries=1)
        reply = client.chat.completions.create(
            model=os.getenv("GROQ_CACHE_MODEL", "openai/gpt-oss-20b"), temperature=0, max_tokens=600,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": MEANING_PROMPT},
                      {"role": "user", "content": f"Previous turns:\n{turns or '(none)'}\n{area_line}\n\n"
                                                  f"Question: {question}"}])
        meaning = json.loads(reply.choices[0].message.content)
    except Exception:   # noqa: BLE001 - rate limit, network, bad JSON: answer without the cache
        return None
    return meaning if isinstance(meaning, dict) and meaning.get("task") in TASKS else None


# ------------------------------------------------------------------ 2. key
# words around a place name that are not part of it (camps keep «مخيم»: it is in their PCBS name)
PLACE_WORDS = re.compile(r"^(مدينة|بلدة|قرية|city of|town of|village of)\s+|\s+(city|town|village)$", re.I)


def _resolve_place(name: str) -> tuple[str, bool]:
    """(PCBS code, True) if the name is exactly one locality; else (normalized name, False)."""
    from pcbs_server.server import find_locality   # plain Python: reads the PCBS CSV files
    name = PLACE_WORDS.sub("", str(name)).strip()   # «مدينة رام الله» / "Ramallah city" -> the name only
    found = find_locality(name)
    if found.get("status") == "ok" and found["count"] == 1:
        return found["matches"][0]["pcbs_code"], True
    return normalize(name), False


def _area_signature(S) -> dict:
    """What the user chose on the map: the study area, its radius, and the route points A/B."""
    a = S.study_area or {}
    sig = {"kind": a.get("kind")}
    if a.get("kind") == "locality":
        sig["code"] = a["locality"]["pcbs_code"]
    elif a.get("kind") == "point":
        sig["point"] = [round(v, 5) for v in a["point"]]
        sig["radius_m"] = a.get("radius_m")
    elif a.get("kind") == "polygon":
        sig["shape"] = hashlib.sha256(json.dumps(a["geometry"], sort_keys=True).encode()).hexdigest()[:16]
    sig["route_points"] = {k: [round(v, 5) for v in p] for k, p in sorted(S.route_points.items()) if p}
    return sig


def _number(value):
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return normalize(str(value))


def key_for(meaning: dict, S, question: str = "") -> str | None:
    """The cache key of this meaning in this session, or None (never cached).
    Rules/document questions are keyed by their normalized TEXT, not by the model's topic words: these
    words vary, and «سكن أ» vs «سكن ب» must never share a key. So only a repeat of the same question hits."""
    task = meaning.get("task")
    if task in ("other", "association"):
        return None
    places, all_resolved = [], True
    for name in meaning.get("places") or []:
        code, ok = _resolve_place(name)
        places.append(code)
        all_resolved = all_resolved and ok
    canonical = {
        "task": task, "asks": meaning.get("asks") if meaning.get("asks") in ASKS else "other",
        "places": sorted(set(places)),
        "facility_types": sorted(set(meaning.get("facility_types") or [])),
        "numbers": {k: _number(v) for k, v in sorted((meaning.get("numbers") or {}).items()) if v not in (None, "")},
        # rules and GeoMOLG questions: «سكن أ» vs «سكن ب», or Area C vs land cover, must never share a key
        "topic": " ".join(re.findall(r"\w+", normalize(question))) if task in ("documents", "landuse") else "",
        "route_to": normalize(meaning.get("route_to") or ""),
        "language": S.language,
    }
    # The map selection is part of the key unless the answer clearly cannot depend on it:
    # every named place is exactly one PCBS locality (or a governorate, for enrolment), the task is
    # not about a clicked point / route points, AND nothing else is selected on the map. With a drawn
    # area selected, «… في نابلس» may be answered for the drawn area: that is a different answer.
    uses_map = bool(meaning.get("uses_map"))
    if task in NO_AREA_TASKS:
        independent = not uses_map
    elif task == "enrolment":
        independent = bool(places) and not uses_map
    else:
        independent = bool(places) and all_resolved and not uses_map and task not in MAP_TASKS \
            and selection_is_named(S, places)
    if not independent:
        canonical["area"] = _area_signature(S)
    if task in LAST_DISTANCE_TASKS and "distance_m" not in canonical["numbers"]:
        canonical["last_distance"] = dict(sorted(S.last_distance.items()))
    return hashlib.sha256(json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def selection_is_named(S, codes: list[str]) -> bool:
    """True if nothing is selected on the map, or the selection is one of the named localities."""
    area = S.study_area
    return area is None or (area.get("kind") == "locality" and area["locality"]["pcbs_code"] in codes)


@lru_cache
def data_version(tool_names: tuple) -> str:
    """Changes whenever the data, the prompt, the tools or CACHE_VERSION change."""
    h = hashlib.sha256(CACHE_VERSION.encode())
    for path in sorted((ROOT / "pcbs_server" / "data").glob("*.csv")) + [ROOT / "docs_server" / "documents" /
                                                                          "catalogue.csv"]:
        if path.exists():
            h.update(path.read_bytes())
    h.update(SYSTEM_PROMPT.encode())
    h.update(json.dumps(sorted(tool_names)).encode())
    return h.hexdigest()[:20]


# ------------------------------------------------------------------ 3. read / write
def lookup(key: str, version: str) -> dict | None:
    """The saved answer for this key (and counts the hit), or None."""
    try:
        row = db.one("""
            UPDATE answer_cache SET hits = hits + 1
            WHERE key = %(key)s AND data_version = %(v)s
              AND created_at > now() - make_interval(days => %(days)s)
            RETURNING result, session_after, to_char(created_at, 'YYYY-MM-DD HH24:MI') AS created, hits""",
                     {"key": key, "v": version, "days": MAX_AGE_DAYS})
    except db.DatabaseUnavailable:
        return None
    return dict(row) if row else None


def worth_saving(result: dict, error_messages: list[str]) -> bool:
    if result.get("view", {}).get("association") or result.get("view", {}).get("site"):
        return False   # imported snapshot version is separate from the general answer cache; site weights change
    answer = (result.get("answer") or "").strip()
    # An answer of the fallback model (notice "⏳ … usage limit") IS saved: its numbers come from the same
    # tools. With Groq's free tier the main model is often over its per-minute limit, so most answers do.
    if not answer or not result.get("model") or answer in error_messages:
        return False
    if answer.startswith(("⚠️", "⏳")):                      # error and rate-limit messages
        return False
    if answer.rstrip("*_ ").endswith(("?", "؟")):          # the model asked the user something back
        return False
    for entry in result.get("tool_log", []):
        if str(entry.get("result", "")).startswith(NOT_SAVED):
            return False
    return True


def store(key: str, version: str, meaning: dict, question: str, language: str, result: dict,
          session_after: dict) -> None:
    """Save (or replace) one answer. Problems are ignored: saving is only an optimisation."""
    keep = {k: result[k] for k in ("answer", "new_map", "model", "tool_log", "llm_tools")}
    keep["view"] = dict(result["view"])
    if not result["new_map"]:
        keep["view"].pop("layers", None)    # the asker's EARLIER map, not part of this answer
    try:
        db.query("""
            INSERT INTO answer_cache (key, data_version, meaning, question, language, result, session_after)
            VALUES (%(key)s, %(v)s, %(meaning)s, %(q)s, %(lang)s, %(result)s, %(after)s)
            ON CONFLICT (key) DO UPDATE SET data_version = EXCLUDED.data_version, meaning = EXCLUDED.meaning,
                question = EXCLUDED.question, language = EXCLUDED.language, result = EXCLUDED.result,
                session_after = EXCLUDED.session_after, created_at = now(), hits = 0""",
                 {"key": key, "v": version, "meaning": json.dumps(meaning, ensure_ascii=False), "q": question,
                  "lang": language, "result": json.dumps(keep, ensure_ascii=False, default=str),
                  "after": json.dumps(session_after, ensure_ascii=False, default=str)})
    except (db.DatabaseUnavailable, TypeError, ValueError):
        pass


def session_state(S) -> dict:
    """The parts of the session an answer can change (study area, last distances, report)."""
    return copy.deepcopy({"study_area": S.study_area, "last_distance": S.last_distance,
                          "last_gap_type": S.last_gap_type, "report": S.report})


def changes(before: dict, S) -> dict:
    """Only what THIS answer changed in the session. Saved answers are shared by all users: a hit must
    not replace another user's own study area or distances with the first asker's."""
    after = session_state(S)
    return {k: v for k, v in after.items() if v != before.get(k)}


def state_to_save(before: dict, S, meaning: dict, result: dict) -> dict:
    """What a hit must change in the asker's session: what this answer changed, plus the study area when
    the answer's map shows a NAMED locality that was already selected (then the area did not change, but
    the next user must be moved there too, or their report and follow-ups would use their own area).
    Only a locality named in the question is copied: never the first asker's own point or drawing."""
    changed = changes(before, S)
    area = S.study_area or {}
    if result.get("new_map") and area.get("kind") == "locality" and "study_area" not in changed:
        named = {_resolve_place(p)[0] for p in meaning.get("places") or []}
        if area["locality"]["pcbs_code"] in named:
            changed["study_area"] = copy.deepcopy(area)
    return changed


def restore(S, saved: dict) -> None:
    """Apply the session changes the saved answer made (so follow-up questions work the same)."""
    changed = saved["session_after"]
    if "study_area" in changed:
        S.study_area = changed["study_area"]
        if S.study_area:                     # JSON turned the tuples into lists
            S.study_area["point"] = tuple(S.study_area["point"])
            S.study_area["bbox"] = tuple(S.study_area["bbox"])
    if "last_distance" in changed:
        S.last_distance = changed["last_distance"] or {}
    if "last_gap_type" in changed:
        S.last_gap_type = changed["last_gap_type"]
    if "report" in changed:
        S.report = changed["report"]


def hit_entry(saved: dict, language: str) -> dict:
    """The tool-log line that says the answer came from the saved results."""
    from agent.tool_reasons import reason_for
    why = reason_for("answer_cache (hit)")
    return {"time": datetime.now().strftime("%H:%M:%S"), "server": "postgis", "tool": "answer_cache (hit)",
            "inputs": json.dumps({"saved": saved["created"], "hits": saved["hits"]}),
            "result": "ok", "duration_s": 0, "reason": "", "why_ar": why["ar"], "why_en": why["en"],
            "step_ar": why["step_ar"], "step_en": why["step_en"]}
