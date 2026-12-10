"""RAG step: embed master-profile chunks in FAISS and retrieve those most relevant to a JD."""
from __future__ import annotations

from dataclasses import dataclass, field

import faiss
import numpy as np

from ..models.schemas import ParsedJD, ProfileData
from .embeddings import get_embedder
from .skills import canonicalize, find_skills


@dataclass
class Chunk:
    idx: int
    section: str  # experience | project | skills | summary | education
    entry: int  # index of the entry within its section (-1 if n/a)
    bullet: int  # index of the bullet within the entry (-1 if n/a)
    text: str  # text that is embedded
    raw: str  # the original bullet / line


@dataclass
class MatchResult:
    score: float
    label: str
    matched: list[str]
    gaps: list[str]
    ranked: list[tuple[Chunk, float]] = field(default_factory=list)  # all chunks, best first
    semantic: float = 0.0
    required_coverage: float = 0.0
    preferred_coverage: float = 0.0


def build_chunks(profile: ProfileData) -> list[Chunk]:
    chunks: list[Chunk] = []

    def add(section, entry, bullet, text, raw):
        if raw and raw.strip():
            chunks.append(Chunk(len(chunks), section, entry, bullet, text, raw.strip()))

    if profile.basics.summary:
        add("summary", -1, -1, profile.basics.summary, profile.basics.summary)
    for i, e in enumerate(profile.experience):
        for j, b in enumerate(e.bullets):
            add("experience", i, j, f"{e.title} at {e.company}: {b}", b)
    for i, p in enumerate(profile.projects):
        tech = ", ".join(p.tech)
        for j, b in enumerate(p.bullets):
            add("project", i, j, f"Project {p.name} ({tech}): {b}", b)
    for i, g in enumerate(profile.skills):
        if g.items:
            add("skills", i, -1, f"{g.category}: {', '.join(g.items)}", ", ".join(g.items))
    return chunks


def profile_text(profile: ProfileData) -> str:
    parts = [profile.basics.summary]
    for e in profile.experience:
        parts += [e.title, e.company, *e.bullets]
    for p in profile.projects:
        parts += [p.name, *p.tech, *p.bullets]
    for g in profile.skills:
        parts += [g.category, *g.items]
    for ed in profile.education:
        parts += [ed.degree, ed.field, *ed.details]
    parts += profile.certifications
    return "\n".join(x for x in parts if x)


class ProfileIndex:
    def __init__(self, profile: ProfileData):
        self.profile = profile
        self.chunks = build_chunks(profile)
        self.embedder = get_embedder()
        self.index = None
        if self.chunks:
            vecs = self.embedder.embed([c.text for c in self.chunks])
            self.index = faiss.IndexFlatIP(vecs.shape[1])
            self.index.add(np.ascontiguousarray(vecs, dtype="float32"))

    def search(self, query: str, k: int | None = None) -> list[tuple[Chunk, float]]:
        if self.index is None or not query.strip():
            return []
        k = min(k or len(self.chunks), len(self.chunks))
        q = np.ascontiguousarray(self.embedder.embed([query]), dtype="float32")
        scores, ids = self.index.search(q, k)
        return [(self.chunks[i], float(s)) for s, i in zip(scores[0], ids[0], strict=True) if i != -1]


def jd_query(jd: ParsedJD) -> str:
    return " ".join([jd.title, *jd.required_skills, *jd.preferred_skills, *jd.responsibilities])


def _covered(term: str, profile_skills: set[str], text_low: str) -> bool:
    canon = canonicalize(term)
    if canon in profile_skills:
        return True
    return term.strip().lower() in text_low


def label_for(score: float) -> str:
    return "Strong" if score >= 75 else "Partial" if score >= 50 else "Weak"


def match(profile: ProfileData, jd: ParsedJD, index: ProfileIndex | None = None) -> MatchResult:
    index = index or ProfileIndex(profile)
    text = profile_text(profile)
    text_low = text.lower()
    have = set(find_skills(text))

    req = jd.required_skills
    pref = [p for p in jd.preferred_skills if p not in req]
    req_hit = [t for t in req if _covered(t, have, text_low)]
    pref_hit = [t for t in pref if _covered(t, have, text_low)]
    matched = req_hit + pref_hit
    gaps = [t for t in req if t not in req_hit] + [t for t in pref if t not in pref_hit]

    ranked = index.search(jd_query(jd))
    top = [max(0.0, s) for _, s in ranked[:5]]
    semantic = float(np.mean(top)) if top else 0.0
    # cosine of unrelated text sits near 0.1-0.3 for sentence embeddings; stretch to a 0..1 band.
    semantic_n = min(1.0, max(0.0, (semantic - 0.15) / 0.55))

    req_cov = len(req_hit) / len(req) if req else 0.0
    pref_cov = len(pref_hit) / len(pref) if pref else 0.0

    if req or pref:
        if req and pref:
            score = 0.50 * req_cov + 0.15 * pref_cov + 0.35 * semantic_n
        elif req:
            score = 0.60 * req_cov + 0.40 * semantic_n
        else:
            score = 0.40 * pref_cov + 0.60 * semantic_n
    else:
        score = semantic_n
    score = round(score * 100, 1)
    return MatchResult(
        score=score, label=label_for(score), matched=matched, gaps=gaps, ranked=ranked,
        semantic=semantic, required_coverage=req_cov, preferred_coverage=pref_cov,
    )
