"""Help choose DOCS_MIN_SIMILARITY (the "no match" threshold of the document search).

    python -m scripts.calibrate_docs        (Docker: docker compose run --rm app python -m scripts.calibrate_docs)

It runs the document test questions (D1-D6 in tests/test_questions.csv) with the threshold
switched off and prints the best vector similarity for each. Choose a threshold BELOW the
answerable questions (D1-D5) and ABOVE the unanswerable one (D6), then put it in .env.
"""
import csv
import os
import sys
from pathlib import Path

os.environ["DOCS_MIN_SIMILARITY"] = "0"
from docs_server import server  # noqa: E402  (import after setting the variable)

ROOT = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rows = [r for r in csv.DictReader(open(ROOT / "tests" / "test_questions.csv", encoding="utf-8"))
            if r["id"].startswith("D")]
    for r in rows:
        out = server.search_documents(r["question"])
        if out["status"] != "ok":
            print(f"{r['id']}: {out['status']}")
            continue
        top = out["passages"][0]
        best = max(p["similarity"] for p in out["passages"])
        print(f"{r['id']}: best similarity {best:.3f} | top: {top['title_ar']} p.{top['page']} "
              f"art.{top['article'] or '-'} | {top['text'][:70]}…")
    print("\nSet DOCS_MIN_SIMILARITY in .env between the D6 value and the lowest D1-D5 value.")
