"""Interview-experience knowledge base: ingest real interview reports and retrieve
the ones relevant to a company/role/JD. Sources: pasted text (always available),
and optional scrapers for GeeksforGeeks and Reddit (both allow programmatic access;
Glassdoor/LeetCode Discuss are excluded — see README for why).
"""
from __future__ import annotations

import hashlib
import logging
import re

import faiss
import numpy as np
from sqlalchemy.orm import Session

from ..models.orm import InterviewDoc
from .embeddings import get_embedder

log = logging.getLogger(__name__)
_WS = re.compile(r"\s+")


def content_hash(text: str) -> str:
    return hashlib.sha256(_WS.sub(" ", text.strip().lower()).encode()).hexdigest()


def chunk_text(text: str, max_chars: int = 900) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    cur = ""
    for p in paras:
        if len(cur) + len(p) + 1 > max_chars and cur:
            chunks.append(cur)
            cur = p
        else:
            cur = (cur + "\n" + p).strip()
    if cur:
        chunks.append(cur)
    return chunks or [text.strip()]


def ingest_text(db: Session, text: str, company: str = "", role: str = "", source: str = "paste") -> InterviewDoc | None:
    h = content_hash(text)
    existing = db.query(InterviewDoc).filter_by(content_hash=h).one_or_none()
    if existing:
        return None
    doc = InterviewDoc(company=company.strip(), role=role.strip(), source=source, content_hash=h, text=text.strip())
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


class InterviewIndex:
    """FAISS index over interview-doc chunks, rebuilt from Postgres on demand
    (the filesystem is ephemeral on Render, so the index itself is never persisted)."""

    def __init__(self, db: Session, company: str = "", role: str = ""):
        q = db.query(InterviewDoc)
        if company:
            q = q.filter(InterviewDoc.company.ilike(f"%{company}%"))
        docs = q.all()
        self.fallback_used = False
        if company and not docs:  # widen if nothing for this company
            docs = db.query(InterviewDoc).all()
            self.fallback_used = True
        self.chunks: list[tuple[int, str, str, str]] = []  # (doc_id, company, role, chunk)
        for d in docs:
            for ch in chunk_text(d.text):
                self.chunks.append((d.id, d.company, d.role, ch))
        self.embedder = get_embedder()
        self.index = None
        if self.chunks:
            vecs = self.embedder.embed([c[3] for c in self.chunks])
            self.index = faiss.IndexFlatIP(vecs.shape[1])
            self.index.add(np.ascontiguousarray(vecs, dtype="float32"))

    def search(self, query: str, k: int = 8) -> list[tuple[int, str, str, str, float]]:
        if self.index is None or not query.strip():
            return []
        k = min(k, len(self.chunks))
        q = np.ascontiguousarray(self.embedder.embed([query]), dtype="float32")
        scores, ids = self.index.search(q, k)
        return [(*self.chunks[i], float(s)) for s, i in zip(scores[0], ids[0], strict=True) if i != -1]
