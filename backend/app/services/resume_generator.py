"""Tailor resume bullets + cover letter to a JD.

Hard rule: never fabricate. The LLM may only rephrase/re-emphasise existing bullets, and every
rewrite is checked by `is_safe_rewrite`; unsafe rewrites are discarded and the original bullet
is used instead. Without an LLM (dry-run / no key) bullets are selected and re-ordered only.
"""
from __future__ import annotations

import logging
import re

from ..models.schemas import (
    Basics,
    ParsedJD,
    ProfileData,
    SkillGroup,
    TailoredEntry,
    TailoredResume,
)
from .llm import LLMClient
from .resume_matcher import MatchResult, profile_text
from .skills import canonicalize, tech_terms

log = logging.getLogger(__name__)
_NUM = re.compile(r"\d+(?:[.,]\d+)?")

REWRITE_SYSTEM = (
    "You tailor resume bullets to a job description WITHOUT inventing anything. Rules: "
    "(1) rephrase only - keep every fact, technology, number and outcome exactly as given; "
    "(2) never add a technology, metric, employer, scope or responsibility that is not in the original bullet; "
    "(3) you may reorder phrases and use the job description's wording only where it is a truthful synonym; "
    "(4) start with a strong past-tense verb, keep each bullet under 28 words, no first person. "
    'Return JSON: {"bullets": {"<id>": "<rewritten bullet>"}, "summary": "<2 sentence professional summary using only facts from the profile, or empty string>"}.'
)
LETTER_SYSTEM = (
    "Write a concise, specific cover letter (150-220 words, 3 short paragraphs, no placeholders like [Name]) "
    "for the candidate and job. Use ONLY facts from the candidate evidence provided; do not claim skills or "
    "experience that are not in the evidence. Sign off with the candidate's name. Return JSON: {\"letter\": \"...\"}."
)


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in _NUM.findall(text)}


def is_safe_rewrite(original: str, rewrite: str, allowed_context: str = "") -> bool:
    """True if `rewrite` introduces no new numbers or technologies versus the original."""
    if not rewrite or not rewrite.strip():
        return False
    if _numbers(rewrite) - _numbers(original):
        return False
    allowed = tech_terms(original) | tech_terms(allowed_context)
    if tech_terms(rewrite) - allowed:
        return False
    if len(rewrite.split()) > max(30, int(len(original.split()) * 1.6)):
        return False
    return True


def _fmt_dates(start: str, end: str) -> str:
    if start and end:
        return f"{start} – {end}"
    return start or end


def _chunk_scores(match: MatchResult) -> dict[tuple[str, int, int], float]:
    return {(c.section, c.entry, c.bullet): s for c, s in match.ranked}


def _select_bullets(bullets: list[str], section: str, entry: int, scores: dict, limit: int) -> list[tuple[int, str]]:
    order = sorted(range(len(bullets)), key=lambda j: scores.get((section, entry, j), -1.0), reverse=True)
    keep = sorted(order[:limit], key=lambda j: order.index(j))  # best-first
    return [(j, bullets[j]) for j in keep]


def _reorder_skills(groups: list[SkillGroup], jd: ParsedJD) -> list[SkillGroup]:
    wanted = {canonicalize(t).lower() for t in jd.required_skills + jd.preferred_skills + jd.keywords}
    out = []
    for g in groups:
        items = sorted(g.items, key=lambda s: 0 if canonicalize(s).lower() in wanted else 1)  # stable
        out.append(SkillGroup(category=g.category, items=items))
    # groups containing more JD skills first
    out.sort(key=lambda g: -sum(1 for s in g.items if canonicalize(s).lower() in wanted))
    return out


def build_resume(
    profile: ProfileData, jd: ParsedJD, match: MatchResult, llm: LLMClient | None,
    max_bullets: int = 4,
) -> tuple[TailoredResume, str, int]:
    """Returns (resume, mode, rejected_rewrites). mode is 'llm' or 'reorder-only'."""
    scores = _chunk_scores(match)
    ptext = profile_text(profile)

    # Rank projects by best bullet score, keep top 4 (original order preserved inside the cut).
    proj_rank = sorted(
        range(len(profile.projects)),
        key=lambda i: max([scores.get(("project", i, j), -1.0) for j in range(len(profile.projects[i].bullets))] or [-1.0]),
        reverse=True,
    )
    proj_keep = sorted(proj_rank[:4])

    selected: dict[str, tuple[str, str, int, int, str, str]] = {}  # id -> (section, ..)
    exp_entries: list[tuple[int, list[tuple[int, str]]]] = []
    for i, e in enumerate(profile.experience):
        sel = _select_bullets(e.bullets, "experience", i, scores, max_bullets)
        exp_entries.append((i, sel))
        for j, b in sel:
            selected[f"e{i}.{j}"] = ("experience", "", i, j, b, f"{e.title} {e.company}")
    proj_entries: list[tuple[int, list[tuple[int, str]]]] = []
    for i in proj_keep:
        p = profile.projects[i]
        sel = _select_bullets(p.bullets, "project", i, scores, max_bullets)
        proj_entries.append((i, sel))
        for j, b in sel:
            selected[f"p{i}.{j}"] = ("project", "", i, j, b, f"{p.name} {' '.join(p.tech)}")

    rewrites: dict[str, str] = {}
    summary = profile.basics.summary
    rejected = 0
    mode = "reorder-only"
    if llm is not None and llm.available and selected:
        try:
            payload = (
                f"Target role: {jd.title}\nRequired skills: {', '.join(jd.required_skills)}\n"
                f"Preferred skills: {', '.join(jd.preferred_skills)}\n"
                f"Responsibilities: {'; '.join(jd.responsibilities)}\n\n"
                f"Current summary: {profile.basics.summary or '(none)'}\n\nBullets:\n"
                + "\n".join(f"[{k}] {v[4]}" for k, v in selected.items())
            )
            data = llm.complete_json(REWRITE_SYSTEM, payload, max_tokens=3000)
            for k, new in (data.get("bullets") or {}).items():
                if k not in selected:
                    continue
                orig = selected[k][4]
                ctx = selected[k][5]
                if is_safe_rewrite(orig, str(new), ctx):
                    rewrites[k] = str(new).strip()
                else:
                    rejected += 1
            new_summary = str(data.get("summary") or "").strip()
            if new_summary:
                if (
                    not (_numbers(new_summary) - _numbers(ptext))
                    and not (tech_terms(new_summary) - tech_terms(ptext))
                    and len(new_summary.split()) <= 60
                ):
                    summary = new_summary
                else:
                    rejected += 1
            mode = "llm"
        except Exception as exc:
            log.warning("LLM tailoring failed (%s); falling back to reorder-only", exc)
            rewrites, rejected = {}, 0

    def text_for(prefix: str, i: int, j: int, orig: str) -> str:
        return rewrites.get(f"{prefix}{i}.{j}", orig)

    experience = []
    for i, sel in exp_entries:
        e = profile.experience[i]
        experience.append(TailoredEntry(
            heading=e.title or e.company,
            subheading=", ".join(x for x in (e.company, e.location) if x),
            dates=_fmt_dates(e.start, e.end),
            bullets=[text_for("e", i, j, b) for j, b in sel],
        ))
    projects = []
    for i, sel in proj_entries:
        p = profile.projects[i]
        projects.append(TailoredEntry(
            heading=p.name, subheading=", ".join(p.tech), dates="",
            bullets=[text_for("p", i, j, b) for j, b in sel],
        ))
    education = [
        TailoredEntry(
            heading=ed.institution,
            subheading=", ".join(x for x in (ed.degree, ed.field) if x) + (f" (GPA {ed.gpa})" if ed.gpa else ""),
            dates=_fmt_dates(ed.start, ed.end),
            bullets=list(ed.details),
        ) for ed in profile.education
    ]
    resume = TailoredResume(
        basics=Basics(**profile.basics.model_dump()),
        summary=summary,
        experience=experience,
        projects=projects,
        education=education,
        skills=_reorder_skills(profile.skills, jd),
        certifications=list(profile.certifications),
    )
    return resume, mode, rejected


def template_cover_letter(profile: ProfileData, jd: ParsedJD, match: MatchResult, company: str, role: str) -> str:
    name = profile.basics.name or "Candidate"
    role = role or jd.title or "the role"
    company_s = company or jd.company or "your team"
    evidence = [c.raw for c, _ in match.ranked if c.section in ("experience", "project")][:2]
    matched = match.matched[:5]
    p1 = f"Dear Hiring Team,\n\nI am writing to apply for the {role} position at {company_s}."
    if matched:
        skills_list = ", ".join(matched[:-1]) + (" and " if len(matched) > 1 else "") + matched[-1]
        p1 += f" My background includes hands-on work with {skills_list}, which lines up with what the role asks for."
    body = ""
    if evidence:
        body = "\n\nA few examples of that work:\n" + "\n".join(f"- {e.rstrip('.')}." for e in evidence)
    edu = ""
    if profile.education:
        ed = profile.education[0]
        if ed.institution:
            edu = (
                f"\n\nI am currently studying {ed.field or ed.degree} at {ed.institution}, and I am looking "
                "for a role where I can keep building production-grade skills."
            )
    close = (
        f"\n\nThank you for your time and consideration. I would welcome the chance to discuss how I can "
        f"contribute to {company_s}.\n\nSincerely,\n{name}"
    )
    return p1 + body + edu + close


def generate_cover_letter(
    profile: ProfileData, jd: ParsedJD, match: MatchResult, company: str, role: str, llm: LLMClient | None,
) -> str:
    fallback = template_cover_letter(profile, jd, match, company, role)
    if llm is None or not llm.available:
        return fallback
    evidence = [c.raw for c, _ in match.ranked if c.section in ("experience", "project")][:6]
    try:
        data = llm.complete_json(
            LETTER_SYSTEM,
            f"Candidate: {profile.basics.name}\nRole: {role or jd.title} at {company or jd.company}\n"
            f"Job needs: {', '.join(jd.required_skills + jd.preferred_skills)}\n"
            f"Candidate skills that match: {', '.join(match.matched)}\n"
            f"Candidate evidence:\n- " + "\n- ".join(evidence),
            max_tokens=900,
        )
        letter = str(data.get("letter", "")).strip()
    except Exception as exc:
        log.warning("cover letter LLM failed (%s); using template", exc)
        return fallback
    ptext = profile_text(profile)
    if not letter or (tech_terms(letter) - tech_terms(ptext) - tech_terms(company + " " + role)):
        log.warning("cover letter claimed skills outside profile; using template")
        return fallback
    return letter
