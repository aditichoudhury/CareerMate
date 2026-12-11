"""Generate interview questions grounded in the interview KB, and give structured
feedback on a candidate's answer. Falls back to template questions / a heuristic
rubric if no LLM is available, but never fabricates a "grounded" source."""
from __future__ import annotations

import logging
import re

from sqlalchemy.orm import Session

from ..models.schemas import Feedback, ParsedJD, Question
from .interview_kb import InterviewIndex
from .llm import LLMClient
from .skills import find_skills

log = logging.getLogger(__name__)

QGEN_SYSTEM = (
    "You write interview-prep questions. Use the supplied REAL interview-experience excerpts as grounding: "
    "when an excerpt clearly implies a question, use or closely paraphrase it and mark grounded=true with its "
    "doc id(s). You may also add generic behavioral/technical questions for this role when excerpts run out; "
    "mark those grounded=false with an empty source list. Never claim a question came from an excerpt if it didn't. "
    'Return JSON: {"questions": [{"question": str, "category": "behavioral"|"technical"|"company-specific", '
    '"grounded": bool, "source_doc_ids": [int]}]}'
)
FEEDBACK_SYSTEM = (
    "You are an interview coach. Score the candidate's answer honestly on three 0-10 scales: clarity, "
    "structure (STAR adherence for behavioral questions), technical_accuracy. Give concrete strengths, "
    "concrete improvements, and a rewritten improved_answer that stays truthful to what the candidate said "
    "(do not invent experience). "
    'Return JSON: {"clarity": int, "structure": int, "technical_accuracy": int, "strengths": [str], '
    '"improvements": [str], "improved_answer": str}'
)

_TECH_CUES = re.compile(r"(design|implement|optimi[sz]e|algorithm|complexity|debug|architecture|system|code|model|pipeline)", re.IGNORECASE)


def _template_questions(jd: ParsedJD, count: int) -> list[Question]:
    beh = [
        "Tell me about a project you're most proud of and your specific role in it.",
        "Describe a time you disagreed with a teammate or mentor. How did you handle it?",
        "Tell me about a time you had to learn something new quickly to finish a project.",
        "Describe a mistake you made in a project and what you'd do differently.",
        "How do you prioritize when you have multiple deadlines at once?",
    ]
    tech = [f"Walk me through how you would approach a problem involving {s}." for s in (jd.required_skills[:5] or ["a system you've built"])]
    tech += [
        "Explain a core trade-off you considered in one of your ML/AI projects.",
        "How would you evaluate whether a model you built is good enough to ship?",
    ]
    out = [Question(question=q, category="behavioral", grounded=False, source_doc_ids=[]) for q in beh]
    out += [Question(question=q, category="technical", grounded=False, source_doc_ids=[]) for q in tech]
    return out[:count]


def generate_questions(
    db: Session, jd: ParsedJD, company: str, role: str, count: int, llm: LLMClient | None,
) -> tuple[list[Question], bool]:
    """Returns (questions, used_fallback_corpus) — the latter true if no company-specific docs existed."""
    index = InterviewIndex(db, company=company)
    query = f"{role or jd.title} interview questions {' '.join(jd.required_skills)}"
    hits = index.search(query, k=12)
    excerpt_block = "\n".join(f"[doc {d}] ({c}/{r}) {text[:400]}" for d, c, r, text, _ in hits)

    if llm is not None and llm.available:
        try:
            payload = (
                f"Target role: {role or jd.title} at {company or jd.company or 'the company'}\n"
                f"Key skills: {', '.join(jd.required_skills + jd.preferred_skills)}\n"
                f"Requested count: {count}\n\n"
                + (f"Real interview-experience excerpts:\n{excerpt_block}" if excerpt_block else "No excerpts available for this company/role; use generic but role-appropriate questions.")
            )
            data = llm.complete_json(QGEN_SYSTEM, payload, max_tokens=2500)
            raw = data.get("questions", [])
            valid_ids = {d for d, *_ in [(h[0],) for h in hits]}
            qs = []
            for item in raw[:count]:
                ids = [i for i in item.get("source_doc_ids", []) if i in valid_ids]
                grounded = bool(item.get("grounded")) and bool(ids)
                cat = item.get("category") if item.get("category") in ("behavioral", "technical", "company-specific") else "behavioral"
                if item.get("question"):
                    qs.append(Question(question=str(item["question"]), category=cat, grounded=grounded, source_doc_ids=ids))
            if qs:
                return qs, not hits
        except Exception as exc:
            log.warning("question generation LLM failed (%s); using templates", exc)

    # Heuristic fallback: surface excerpts verbatim as "grounded" questions when we have them.
    qs = []
    for doc_id, comp, r, text, _ in hits[: count // 2]:
        first_line = text.strip().splitlines()[0][:200]
        qs.append(Question(
            question=f"(Reported for {comp or company}/{r or role}) {first_line}",
            category="company-specific" if comp else "technical",
            grounded=True, source_doc_ids=[doc_id],
        ))
    qs += _template_questions(jd, count - len(qs))
    return qs[:count], not hits


def _heuristic_feedback(question: str, answer: str, category: str) -> Feedback:
    words = answer.split()
    n = len(words)
    clarity = 8 if 40 <= n <= 220 else 5 if n > 15 else 2
    has_star = category == "behavioral" and any(
        k in answer.lower() for k in ("situation", "task", "result", "i was responsible", "outcome", "so i", "which led")
    )
    structure = 8 if has_star else (6 if category != "behavioral" else 4)
    tech_hits = len(find_skills(answer))
    technical = min(10, 4 + tech_hits) if _TECH_CUES.search(question) or category == "technical" else 6
    overall = round((clarity + structure + technical) / 3, 1)
    strengths = []
    improvements = []
    if n < 15:
        improvements.append("The answer is quite short — add specifics: what you did, how, and the outcome.")
    else:
        strengths.append("Gave a substantive answer with enough detail to follow.")
    if category == "behavioral" and not has_star:
        improvements.append("Structure it with Situation → Task → Action → Result (STAR) for clarity.")
    elif category == "behavioral":
        strengths.append("Followed a clear situation/action/result structure.")
    if tech_hits == 0 and (category == "technical" or _TECH_CUES.search(question)):
        improvements.append("Name the specific tools/techniques you used, not just the outcome.")
    return Feedback(
        clarity=clarity, structure=structure, technical_accuracy=technical, overall=overall,
        strengths=strengths or ["Answered the question directly."],
        improvements=improvements or ["Quantify the impact with a number or concrete result if you can."],
        improved_answer="", mode="heuristic",
    )


def evaluate_answer(question: str, answer: str, category: str, jd_text: str, llm: LLMClient | None) -> Feedback:
    if llm is not None and llm.available:
        try:
            data = llm.complete_json(
                FEEDBACK_SYSTEM,
                f"Question ({category}): {question}\n\nCandidate answer:\n{answer}\n\n"
                + (f"Relevant JD context:\n{jd_text[:2000]}" if jd_text else ""),
                max_tokens=1200,
            )
            c, s, t = int(data.get("clarity", 5)), int(data.get("structure", 5)), int(data.get("technical_accuracy", 5))
            return Feedback(
                clarity=max(0, min(10, c)), structure=max(0, min(10, s)), technical_accuracy=max(0, min(10, t)),
                overall=round((c + s + t) / 3, 1),
                strengths=[str(x) for x in data.get("strengths", [])][:5],
                improvements=[str(x) for x in data.get("improvements", [])][:5],
                improved_answer=str(data.get("improved_answer", ""))[:2000], mode="llm",
            )
        except Exception as exc:
            log.warning("feedback LLM failed (%s); using heuristic rubric", exc)
    return _heuristic_feedback(question, answer, category)
