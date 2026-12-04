"""Turns text into vectors (embeddings) for the document search.

The model runs locally (Groq has no embedding models). It is chosen with the
EMBED_MODEL setting in .env:
  - intfloat/multilingual-e5-base  (default, good Arabic support)
  - BAAI/bge-m3                    (alternative, bigger)
  - fake                           (tiny hashing model, ONLY for automated tests)

The first time a real model is used it is downloaded (~1 GB) and cached.
"""
import hashlib
import os

import numpy as np

from common.text import tokenize

_model = None


def model_name() -> str:
    return os.getenv("EMBED_MODEL", "intfloat/multilingual-e5-base")


def _fake_embed(texts: list[str]) -> np.ndarray:
    """Bag-of-words hashing vectors: no download, good enough for tests."""
    vectors = np.zeros((len(texts), 256), dtype=np.float32)
    for i, text in enumerate(texts):
        for token in tokenize(text):
            vectors[i, int(hashlib.md5(token.encode()).hexdigest(), 16) % 256] += 1
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.maximum(norms, 1e-9)


def _embed(texts: list[str], prefix: str) -> np.ndarray:
    global _model
    name = model_name()
    if name == "fake":
        return _fake_embed(texts)
    if _model is None:
        from sentence_transformers import SentenceTransformer  # slow import, so do it lazily
        _model = SentenceTransformer(name, device="cpu")
    if "e5" in name.lower():  # e5 models need these prefixes
        texts = [f"{prefix}: {t}" for t in texts]
    return _model.encode(texts, normalize_embeddings=True, batch_size=16, show_progress_bar=False)


def embed_passages(texts: list[str]) -> np.ndarray:
    return _embed(texts, "passage")


def embed_query(text: str) -> np.ndarray:
    return _embed([text], "query")[0]
