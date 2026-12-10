"""ATS checks: rule-based formatting/content rules + keyword coverage against the JD."""
from __future__ import annotations

import re

from ..models.schemas import ATSIssue, ATSReport, ParsedJD, TailoredResume
from .skills import canonicalize

STANDARD_HEADINGS = {"summary", "experience", "education", "skills", "projects", "certifications"}
_EMAIL = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$")
_PHONE = re.compile(r"\d{7,}")
_DATE = re.compile(r"(19|20)\d{2}|present|current", re.IGNORECASE)
_WEIRD = re.compile(r"[←-⇿☀-➿\U0001F300-\U0001FAFF■-◿]")  # arrows, dingbats, emoji, boxes


def resume_to_text(r: TailoredResume) -> str:
    lines = [r.basics.name, r.basics.email, r.basics.phone, r.basics.location, *r.basics.links, r.summary]
    for sec in (r.experience, r.projects, r.education):
        for e in sec:
            lines += [e.heading, e.subheading, e.dates, *e.bullets]
    for g in r.skills:
        lines += [g.category, *g.items]
    lines += r.certifications
    return "\n".join(x for x in lines if x)


def check(resume: TailoredResume, jd: ParsedJD | None = None) -> ATSReport:
    issues: list[ATSIssue] = []
    b = resume.basics

    def add(sev, code, msg):
        issues.append(ATSIssue(severity=sev, code=code, message=msg))

    if not b.name.strip():
        add("error", "missing_name", "Add your name so it appears at the top of the resume.")
    if not _EMAIL.match(b.email.strip()):
        add("error", "bad_email", "Email is missing or not a plain address (name@domain.com).")
    if not _PHONE.search(re.sub(r"\D", "", b.phone) or ""):
        add("warning", "missing_phone", "Add a phone number; many ATS forms require one.")
    if not resume.experience and not resume.projects:
        add("error", "no_content", "No experience or projects: the ATS has nothing to score.")
    if not resume.education:
        add("warning", "missing_education", "Education section is empty.")
    if not resume.skills or not any(g.items for g in resume.skills):
        add("warning", "missing_skills", "Add a Skills section; ATS filters match on it first.")

    for sec_name, sec in (("Experience", resume.experience), ("Projects", resume.projects)):
        for e in sec:
            if sec_name == "Experience" and e.dates and not _DATE.search(e.dates):
                add("warning", "date_format", f"'{e.heading}': dates should include a year (e.g. Jun 2024 – Aug 2024).")
            if sec_name == "Experience" and not e.dates:
                add("warning", "missing_dates", f"'{e.heading}' has no dates.")
            if not e.bullets:
                add("warning", "no_bullets", f"'{e.heading}' has no bullet points.")
            for bl in e.bullets:
                n = len(bl.split())
                if n > 35:
                    add("info", "long_bullet", f"A bullet under '{e.heading}' has {n} words; aim for under 28.")
                if n < 4:
                    add("info", "short_bullet", f"A bullet under '{e.heading}' is very short ({n} words).")

    text = resume_to_text(resume)
    if _WEIRD.search(text):
        add("error", "special_glyphs", "Icons/emoji/arrow glyphs found; ATS parsers often drop or garble them. Use plain text.")
    total_words = len(text.split())
    if total_words > 750:
        add("warning", "too_long", f"~{total_words} words; a one-page resume should stay under ~650.")
    if total_words < 120:
        add("warning", "too_short", f"Only ~{total_words} words; the resume looks thin.")
    if len(b.links) > 4:
        add("info", "many_links", "More than 4 links; keep LinkedIn, GitHub and one portfolio link.")

    missing: list[str] = []
    if jd is not None:
        low = text.lower()
        have = {canonicalize(s).lower() for g in resume.skills for s in g.items}
        for term in jd.required_skills + jd.preferred_skills:
            if term.lower() not in low and canonicalize(term).lower() not in have:
                missing.append(term)
        req_missing = [t for t in jd.required_skills if t in missing]
        if req_missing:
            add("warning", "missing_required_keywords",
                f"Required keywords not found: {', '.join(req_missing[:8])}. Only add them if you genuinely have the skill.")

    penalty = {"error": 20, "warning": 7, "info": 2}
    score = max(0, 100 - sum(penalty[i.severity] for i in issues))
    return ATSReport(score=score, issues=issues, missing_keywords=missing)
