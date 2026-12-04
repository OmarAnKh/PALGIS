"""Start script used by Docker (and usable locally): python scripts/start.py

1. Rebuilds the document index if the PDFs or catalogue.csv changed
   (the first real build downloads the embedding model, ~1 GB, once).
2. Starts the FastAPI backend on port 8000. It serves the API (/api/...) and the built
   React app (/), and starts the MCP servers.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from docs_server import build_index  # noqa: E402

if __name__ == "__main__":
    if build_index.index_is_stale():
        docs = build_index.read_catalogue()
        if docs:
            print(f"Documents changed: indexing {len(docs)} catalogue entries "
                  "(first time: downloading the embedding model, please wait)...", flush=True)
        result = build_index.build()
        print(f"Index ready: {result['passages']} passages.", flush=True)
    else:
        print("Document index is up to date.", flush=True)
    print("\n  PalGIS Assistant: open http://localhost:8000 in your browser"
          "\n  (API documentation: http://localhost:8000/docs)\n", flush=True)
    os.execvp(sys.executable, [sys.executable, "-m", "uvicorn", "backend.main:app",
                               "--host", "0.0.0.0", "--port", "8000"])
