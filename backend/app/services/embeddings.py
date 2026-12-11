"""Text embeddings with two real backends.

* fastembed  - small ONNX sentence-embedding model (default in production).
* hashing    - deterministic lexical embedding (signed feature hashing over word
               unigrams/bigrams, sublinear tf, L2-normalised). No download needed;
               used automatically when the model can't be fetched (e.g. offline CI).
"""
from __future__ import annotations

import hashlib
import logging
import re
import threading

import numpy as np

from ..config import get_settings

log = logging.getLogger(__name__)
_TOKEN = re.compile(r"[a-z0-9][a-z0-9+#.\-]*")
_STOP = frozenset(
    ["a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have", "in", "is", "it", "of", "on", "or", "that", "the", "to", "with", "we", "you", "your", "our", "will", "can", "this", "their", "they", "them", "into", "using", "use", "used", "work", "working", "experience", "years", "year"]
)


class HashingEmbedder:
    name = "hashing"

    def __init__(self, dim: int = 512):
        self.dim = dim

    def _tokens(self, text: str) -> list[str]:
        words = [w.strip(".-") for w in _TOKEN.findall(text.lower())]
        words = [w for w in words if w and w not in _STOP]
        return words + [f"{a}_{b}" for a, b in zip(words, words[1:])]

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype="float32")
        for i, t in enumerate(texts):
            for tok in self._tokens(t):
                h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
                out[i, h % self.dim] += 1.0 if (h >> 64) & 1 else -1.0
            out[i] = np.sign(out[i]) * np.sqrt(np.abs(out[i]))
            n = np.linalg.norm(out[i])
            if n:
                out[i] /= n
        return out


class FastEmbedder:
    name = "fastembed"

    def __init__(self, model_name: str):
        from fastembed import TextEmbedding

        self._model = TextEmbedding(model_name)

    def embed(self, texts: list[str]) -> np.ndarray:
        vecs = np.array(list(self._model.embed(texts)), dtype="float32")
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1
        return vecs / norms


_lock = threading.Lock()
_embedder = None


def get_embedder():
    global _embedder
    with _lock:
        if _embedder is not None:
            return _embedder
        s = get_settings()
        backend = s.embedding_backend.lower()
        if backend in ("auto", "fastembed"):
            try:
                _embedder = FastEmbedder(s.embedding_model)
                log.info("Embedding backend: fastembed (%s)", s.embedding_model)
                return _embedder
            except Exception as exc:
                if backend == "fastembed":
                    raise
                log.warning("fastembed unavailable (%s); using hashing embedder", exc)
        _embedder = HashingEmbedder()
        return _embedder


def reset_embedder() -> None:
    global _embedder
    _embedder = None
