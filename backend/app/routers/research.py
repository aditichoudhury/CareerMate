"""Stretch goal: quick company/role research summary. Uses the LLM's own knowledge
when no web-search tool is wired in; this is intentionally best-effort and labelled
as such in the response, since it cannot do a live web search from the backend alone."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..services.auth import require_auth
from ..services.llm import get_llm

router = APIRouter(prefix="/api/research", tags=["research"], dependencies=[Depends(require_auth)])

SYSTEM = (
    "Give a short, factual company/role briefing for interview prep: what the company does, "
    "any notable recent context you're confident about, and 3-5 likely interview focus areas for the role. "
    "If you are not confident about recent news, say so plainly instead of guessing. Keep it under 200 words."
)


class ResearchIn(BaseModel):
    company: str
    role: str = ""


@router.post("")
def research(body: ResearchIn):
    llm = get_llm()
    if not llm.available:
        raise HTTPException(503, "Research needs ANTHROPIC_API_KEY configured (and is best-effort, not live web search).")
    text = llm.complete(SYSTEM, f"Company: {body.company}\nRole: {body.role or 'unspecified'}", max_tokens=600)
    return {"company": body.company, "role": body.role, "summary": text, "note": "Best-effort from model knowledge, not a live web search; verify anything time-sensitive."}
