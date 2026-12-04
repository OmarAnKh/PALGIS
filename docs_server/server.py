"""Docs MCP server (custom, read-only): search Palestinian rules and instructions PDFs (RAG).

Uses the index made by build_index.py. Hybrid search = vector search (ChromaDB)
+ keyword search (BM25), merged with reciprocal-rank fusion (RRF).

Run it on its own (for MCP Inspector):   python -m docs_server.server
"""
import os
import pickle
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from common.text import tokenize
from docs_server import embedder

INDEX_DIR = Path(os.getenv("DOCS_INDEX_DIR", Path(__file__).parent / "index"))
# Calibrate with scripts/calibrate_docs.py: if the best passage's vector similarity is
# below this value, we answer "no_match" instead of returning weak passages.
MIN_SIMILARITY = float(os.getenv("DOCS_MIN_SIMILARITY", "0.80"))
RRF_K = 60          # standard constant for reciprocal-rank fusion
CANDIDATES = 30     # how many results each search method contributes

mcp = FastMCP("docs", log_level="WARNING")
_store = None
_collection = None


def _load():
    """Load the index once (lazily, so the server starts fast)."""
    global _store, _collection
    if _store is None:
        path = INDEX_DIR / "store.pkl"
        _store = pickle.load(open(path, "rb")) if path.exists() else {"passages": [], "pages": {}, "catalogue": []}
        if _store["passages"]:
            import chromadb
            client = chromadb.PersistentClient(path=str(INDEX_DIR / "chroma"),
                                               settings=chromadb.Settings(anonymized_telemetry=False))
            _collection = client.get_collection("passages")
    return _store


def _allowed(p: dict, municipality, doc_type) -> bool:
    if doc_type and p["doc_type"] != doc_type:
        return False
    if municipality and p["municipality"] not in (municipality, "national"):
        return False
    return True


@mcp.tool()
def list_documents() -> dict:
    """List all indexed rules/instructions documents (title, issuer, year, type,
    municipality, page count). Use it when the user asks which documents you can answer from."""
    store = _load()
    pages = {}
    for (doc_id, _page) in store["pages"]:
        pages[doc_id] = pages.get(doc_id, 0) + 1
    docs = [{"doc_id": d["doc_id"], "title_ar": d.get("title_ar"), "title_en": d.get("title_en"),
             "issuer": d.get("issuer"), "year": d.get("year"), "doc_type": d.get("doc_type"),
             "municipality": d.get("municipality"), "pages": pages.get(d["doc_id"], 0),
             "source_url": d.get("source_url")} for d in store["catalogue"]]
    return {"status": "ok", "documents": docs, "count": len(docs)}


@mcp.tool()
def search_documents(query: str, municipality: str | None = None,
                     doc_type: str | None = None, top_k: int = 5) -> dict:
    """Search the Palestinian planning/building rules and instructions documents.
    ALWAYS use this for questions about rules, regulations, setbacks (ارتدادات),
    building ratios (نسبة البناء), floors, permitted uses, licensing (ترخيص) or instructions.
    Returns passages with text, title_ar, page and article to cite, or status 'no_match'.
    Example: «ما هي الارتدادات المطلوبة في منطقة سكن (ب)؟»"""
    store = _load()
    passages = store["passages"]
    if not passages:
        return {"status": "no_documents",
                "reason": "لا توجد وثائق مفهرسة بعد / No documents have been indexed yet"}
    top_k = max(1, min(int(top_k), 10))

    # 1) vector search
    where = {"doc_type": doc_type} if doc_type else None
    res = _collection.query(query_embeddings=[embedder.embed_query(query).tolist()],
                            n_results=min(CANDIDATES, len(passages)), where=where)
    by_id = {p["id"]: p for p in passages}
    vector_ranked = [(pid, 1 - dist) for pid, dist in zip(res["ids"][0], res["distances"][0])
                     if _allowed(by_id[pid], municipality, doc_type)]
    similarity = dict(vector_ranked)

    # 2) keyword search (BM25)
    scores = store["bm25"].get_scores(tokenize(query))
    keyword_ranked = sorted(((passages[i]["id"], s) for i, s in enumerate(scores)
                             if s > 0 and _allowed(passages[i], municipality, doc_type)),
                            key=lambda x: -x[1])[:CANDIDATES]

    # 3) reciprocal-rank fusion: score = sum of 1 / (60 + rank) over both lists
    fused = {}
    for ranking in (vector_ranked, keyword_ranked):
        for rank, (pid, _) in enumerate(ranking, start=1):
            fused[pid] = fused.get(pid, 0) + 1 / (RRF_K + rank)
    best_similarity = max(similarity.values(), default=0)
    if not fused or best_similarity < MIN_SIMILARITY:
        return {"status": "no_match", "best_similarity": round(best_similarity, 3),
                "reason": "لم يُعثر على نص ذي صلة في الوثائق المفهرسة / No relevant passage found"}

    results = []
    for pid, score in sorted(fused.items(), key=lambda x: -x[1])[:top_k]:
        p = by_id[pid]
        results.append({"text": p["text"], "doc_id": p["doc_id"], "title_ar": p["title_ar"],
                        "title_en": p.get("title_en", ""),
                        "issuer": p["issuer"], "year": p["year"], "page": p["page"],
                        "printed_page": p["printed_page"], "article": p["article"],
                        "score": round(score, 4), "similarity": round(similarity.get(pid, 0), 3),
                        "source_url": p["source_url"]})
    return {"status": "ok", "passages": results, "count": len(results)}


@mcp.tool()
def get_passage(doc_id: str, page: int) -> dict:
    """Full text of one page of an indexed document, to show the user the context of a citation."""
    store = _load()
    text = store["pages"].get((doc_id, int(page)))
    if text is None:
        return {"status": "not_available", "reason": "الصفحة غير موجودة / Page not found"}
    doc = next((d for d in store["catalogue"] if d["doc_id"] == doc_id), {})
    return {"status": "ok", "doc_id": doc_id, "page": int(page), "title_ar": doc.get("title_ar", ""),
            "title_en": doc.get("title_en", ""), "text": text, "source_url": doc.get("source_url", "")}


if __name__ == "__main__":
    mcp.run()
