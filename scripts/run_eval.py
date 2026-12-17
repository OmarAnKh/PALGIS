"""Run all test questions and save tests/results.csv.

    python -m scripts.run_eval                 (Docker: docker compose run --rm app python -m scripts.run_eval)
    python -m scripts.run_eval --only 7 8 D1   (just some questions)
    python -m scripts.run_eval --model openai/gpt-oss-20b   (compare models, Phase 3 Arabic check)

For each question it records: the tools the model called, whether an expected tool was used,
the answer, and the duration. The team then checks the numbers manually against the PCBS
tables and Google Maps/QGIS (fill the 'numbers_correct' and 'notes' columns by hand).

Setup column in tests/test_questions.csv:
  point:LAT,LON,RADIUS            - the user clicked a point
  polygon:MINLAT,MINLON,MAXLAT,MAXLON - the user drew a rectangle
  osm_off                         - run with the OSM server switched off
  follow_up_of = id               - reuse the session of that question

Saved answers (agent/answer_cache.py): every question is worked out again (refresh=True) so the tools are
really tested, except the "cache" category, which checks that a repeated / same-meaning question is answered
from the saved result (no tools called) and that a different number is worked out again. To make those
checks mean the same every time, the saved answers are deleted when the evaluation starts.
"""
import argparse
import csv
import os
import sys
import time
from pathlib import Path

from agent.agent import PalGISAgent
from agent.mcp_hub import MCPHub
from agent.session import Session, detect_language
from geo import db
from geo.helpers import box

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "tests" / "test_questions.csv"
RESULTS = ROOT / "tests" / "results.csv"
PAUSE_S = 3  # be gentle with Groq rate limits


def apply_setup(S: Session, setup: str) -> None:
    for part in filter(None, setup.split(";")):
        kind, _, value = part.partition(":")
        if kind == "point":
            lat, lon, r = value.split(",")
            S.set_point(float(lat), float(lon), int(r))
        elif kind == "polygon":
            min_lat, min_lon, max_lat, max_lon = map(float, value.split(","))
            S.set_polygon(box(min_lon, min_lat, max_lon, max_lat))
        elif kind == "route":   # route:start_lat,start_lon,end_lat,end_lon (points A and B set on the map)
            a_lat, a_lon, b_lat, b_lon = map(float, value.split(","))
            S.route_points = {"start": (a_lat, a_lon), "end": (b_lat, b_lon)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--only", nargs="*")
    p.add_argument("--model")
    p.add_argument("--output", type=Path, default=RESULTS,
                   help="Results CSV path (use cache/ for focused development runs)")
    args = p.parse_args()
    if args.model:
        os.environ["GROQ_MODEL"] = args.model

    rows = list(csv.DictReader(open(QUESTIONS, encoding="utf-8")))
    if args.only:
        rows = [r for r in rows if r["id"] in args.only or r["follow_up_of"] in args.only]
    db.query("TRUNCATE answer_cache")   # the "cache" questions must start from no saved answers
    hub, hub_no_osm = MCPHub(), None
    sessions, results = {}, []
    for r in rows:
        if "osm_off" in r["setup"]:
            hub_no_osm = hub_no_osm or MCPHub(disabled={"osm"})
            agent = PalGISAgent(hub_no_osm)
        else:
            agent = PalGISAgent(hub)
        S = sessions.get(r["follow_up_of"]) or Session()
        apply_setup(S, r["setup"])
        S.language = detect_language(r["question"])   # D5 is in English: expect an English answer
        print(f"[{r['id']}] {r['question']}")
        started = time.time()
        out = agent.ask(S, r["question"], refresh=r["category"] != "cache")
        sessions[r["id"]] = S
        expected = [t for t in r["expected_tools"].split("|")]
        called = out["llm_tools"]
        tool_ok = (not called and "" in expected) or any(t in called for t in expected if t)
        results.append({"id": r["id"], "category": r["category"], "question": r["question"],
                        "expected_tools": r["expected_tools"], "tools_called": "|".join(called),
                        "expected_tool_used": "yes" if tool_ok else "no", "model": out["model"],
                        "saved_result": "yes" if out.get("cached") else "",
                        "duration_s": round(time.time() - started, 1), "answer": out["answer"],
                        "expected_behaviour": r["expected_behaviour"],
                        "qgis_expected": r.get("qgis_expected", ""), "numbers_correct": "", "notes": ""})
        print(f"    tools: {called} -> {'OK' if tool_ok else 'CHECK'} ({results[-1]['duration_s']} s)")
        time.sleep(PAUSE_S)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)
    ok = sum(r["expected_tool_used"] == "yes" for r in results)
    print(f"\nCorrect tool: {ok}/{len(results)} (target: at least 85%). Saved {args.output}")


if __name__ == "__main__":
    main()
