"""Extract structured requirements from a pasted job description.

LLM path returns richer output; the heuristic path (dry-run / no key / LLM failure)
uses the skill vocabulary and section cues. Results are cached by JD hash.
"""
from __future__ import annotations

import hashlib
import logging
import re

from sqlalchemy.orm import Session

from ..models.orm import JDCache
from ..models.schemas import ParsedJD
from .llm import LLMClient, get_llm
from .skills import find_skills

log = logging.getLogger(__name__)

PREFERRED_CUES = re.compile(
    r"(preferred|nice[- ]to[- ]have|good to have|bonus|plus\b|desirable|an advantage|optional)", re.IGNORECASE
)
REQUIRED_CUES = re.compile(r"(required|requirements|must have|minimum qualifications|what you.?ll need|qualifications)", re.IGNORECASE)
RESP_CUES = re.compile(r"(responsibilit|what you.?ll do|you will|day[- ]to[- ]day|the role)", re.IGNORECASE)
TITLE_RE = re.compile(
    r"(?:job title|position|role)\s*[:\-]\s*(.+)|^\s*([A-Z][\w/&+\- ]{3,60}"
    r"(?:Engineer|Developer|Scientist|Intern|Analyst|Researcher|Architect|Manager))\s*$",
    re.MULTILINE,
)

SYSTEM = (
    "You extract structured requirements from job descriptions. Return JSON with keys: "
    "title (string), company (string, empty if unknown), seniority (intern|junior|mid|senior|lead|unspecified), "
    "required_skills (array of short skill names), preferred_skills (array), "
    "keywords (array of the most ATS-relevant terms, max 25), responsibilities (array of up to 8 short phrases). "
    "Only include things actually stated in the text."
)


def jd_hash(text: str) -> str:
    norm = re.sub(r"\s+", " ", text.strip().lower())
    return hashlib.sha256(norm.encode()).hexdigest()


def _dedupe(items: list[str]) -> list[str]:
    seen, out = set(), []
    for i in items:
        k = i.strip().lower()
        if k and k not in seen:
            seen.add(k)
            out.append(i.strip())
    return out


def heuristic_parse(text: str) -> ParsedJD:
    required: list[str] = []
    preferred: list[str] = []
    responsibilities: list[str] = []
    mode = "required"
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        is_heading = len(stripped) < 70 and (stripped.endswith(":") or stripped.isupper() or stripped[-1] not in ".;,")
        if is_heading and PREFERRED_CUES.search(stripped):
            mode = "preferred"
        elif is_heading and RESP_CUES.search(stripped):
            mode = "resp"
        elif is_heading and REQUIRED_CUES.search(stripped):
            mode = "required"
        skills = find_skills(stripped)
        inline_pref = bool(PREFERRED_CUES.search(stripped)) and not is_heading
        if mode == "preferred" or inline_pref:
            preferred += skills
        else:
            required += skills
        if mode == "resp" and not is_heading and len(stripped) > 15:
            responsibilities.append(stripped.lstrip("-*• ").strip())
    required = _dedupe(required)
    preferred = [p for p in _dedupe(preferred) if p not in required]
    title_m = TITLE_RE.search(text)
    title = ""
    if title_m:
        title = (title_m.group(1) or title_m.group(2) or "").strip()
    low = text.lower()
    seniority = "unspecified"
    for label, cue in (("intern", "intern"), ("senior", "senior"), ("lead", "lead "), ("junior", "junior"), ("junior", "entry level"), ("junior", "new grad")):
        if cue in low[:600]:
            seniority = label
            break
    return ParsedJD(
        title=title[:120],
        seniority=seniority,
        required_skills=required,
        preferred_skills=preferred,
        keywords=_dedupe(required + preferred),
        responsibilities=responsibilities[:8],
        source="heuristic",
    )


def parse_jd(text: str, db: Session | None = None, llm: LLMClient | None = None) -> ParsedJD:
    h = jd_hash(text)
    if db is not None:
        row = db.query(JDCache).filter_by(jd_hash=h).one_or_none()
        if row is not None:
            return ParsedJD(**row.parsed_json)

    llm = llm or get_llm()
    parsed: ParsedJD
    if llm.available:
        try:
            data = llm.complete_json(SYSTEM, f"Job description:\n\n{text[:12000]}")
            parsed = ParsedJD(
                title=str(data.get("title", ""))[:120],
                company=str(data.get("company", ""))[:120],
                seniority=str(data.get("seniority", ""))[:30],
                required_skills=_dedupe([str(x) for x in data.get("required_skills", [])]),
                preferred_skills=_dedupe([str(x) for x in data.get("preferred_skills", [])]),
                keywords=_dedupe([str(x) for x in data.get("keywords", [])])[:25],
                responsibilities=[str(x) for x in data.get("responsibilities", [])][:8],
                source="llm",
            )
        except Exception as exc:
            log.warning("LLM JD parse failed (%s); using heuristic parser", exc)
            parsed = heuristic_parse(text)
    else:
        parsed = heuristic_parse(text)

    # Only cache LLM results (heuristic ones are free to recompute and shouldn't mask a later LLM run).
    if db is not None and parsed.source == "llm":
        db.add(JDCache(jd_hash=h, parsed_json=parsed.model_dump()))
        db.commit()
    return parsed
