"""Saved heavy steps: the result of a slow PostGIS / pgRouting calculation is kept in the step_cache table,
so a different question that needs the SAME calculation (same function, same inputs, same downloaded data)
reuses it. Shared by all users, kept 7 days (like agent/answer_cache.py).

Used for helpers.coverage_gap, helpers.built_up, helpers.buildings_near_road and routing.fastest_route:

    gap, saved = step_cache.run(helpers.coverage_gap, area, facilities, 500)
    log(..., step_cache.step_name("coverage_gap", saved), ...)     # "saved step: coverage_gap" on a hit

The key = function name + sha256 of the inputs + the download date of every OSM download the inputs name
(a new download under the same key gives a new step key). If the database fails, the function just runs.
"""
import hashlib
import json
import os

from geo import db

MAX_AGE_DAYS = 7
STEP_VERSION = "1"     # bump when the SQL of a saved step changes


def enabled() -> bool:
    """SAVED_RESULTS=0 turns both saved answers and saved steps off (the tests do this)."""
    return os.getenv("SAVED_RESULTS", "1") != "0"


def _stamps(data_keys: list[str]) -> list:
    """When each named OSM download was saved (so new data never reuse old results)."""
    keys = [k for k in data_keys if k]
    if not keys:
        return []
    rows = db.query("""SELECT fetch_key, fetched_at::text AS at FROM feature_fetch WHERE fetch_key = ANY(%(k)s)
                       UNION ALL
                       SELECT fetch_key, fetched_at::text FROM osm_fetch WHERE fetch_key = ANY(%(k)s)
                       ORDER BY 1""", {"k": keys})
    return [[r["fetch_key"], r["at"]] for r in rows]


def key_of(fn, args: tuple, data_keys: list[str]) -> str:
    text = json.dumps({"fn": fn.__name__, "v": STEP_VERSION, "args": args, "data": _stamps(data_keys)},
                      sort_keys=True, ensure_ascii=False, default=str)
    return f"{fn.__name__}:{hashlib.sha256(text.encode()).hexdigest()}"


def run(fn, *args, data_keys: list[str] = (), keep=lambda result: True):
    """fn(*args), or its saved result. Returns (result, saved) where saved is None (calculated now)
    or {"created": "YYYY-MM-DD HH:MM", "hits": n}. keep(result) says whether a new result may be saved."""
    if not enabled():
        return fn(*args), None
    try:
        key = key_of(fn, args, list(data_keys))
        row = db.one("""
            UPDATE step_cache SET hits = hits + 1
            WHERE key = %(key)s AND created_at > now() - make_interval(days => %(days)s)
            RETURNING result, to_char(created_at, 'YYYY-MM-DD HH24:MI') AS created, hits""",
                     {"key": key, "days": MAX_AGE_DAYS})
    except (db.DatabaseUnavailable, TypeError, ValueError):
        return fn(*args), None
    if row:
        return row["result"], {"created": row["created"], "hits": row["hits"]}
    result = fn(*args)
    if keep(result):
        try:
            db.query("""INSERT INTO step_cache (key, step, result) VALUES (%(key)s, %(step)s, %(result)s)
                        ON CONFLICT (key) DO UPDATE SET result = EXCLUDED.result, created_at = now(), hits = 0""",
                     {"key": key, "step": fn.__name__, "result": json.dumps(result, ensure_ascii=False, default=str)})
        except (db.DatabaseUnavailable, TypeError, ValueError):
            pass
    return result, None


def step_name(name: str, saved: dict | None) -> str:
    """The tool-log name: "saved step: <name>" when the result came from the step cache."""
    return f"saved step: {name}" if saved else name
