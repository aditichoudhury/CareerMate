"""DOCX export: single column, standard fonts, real Word bullet lists (ATS-parseable)."""
from __future__ import annotations

from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from ..models.schemas import TailoredResume

FONT = "Calibri"


def _run(par, text, bold=False, size=10.5, italic=False):
    r = par.add_run(text)
    r.bold, r.italic = bold, italic
    r.font.name = FONT
    r.font.size = Pt(size)
    return r


def _section(doc, title):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    _run(p, title.upper(), bold=True, size=11)
    return p


def _entry(doc, e):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    _run(p, e.heading, bold=True)
    if e.dates:
        _run(p, f"  |  {e.dates}")
    if e.subheading:
        p2 = doc.add_paragraph()
        p2.paragraph_format.space_after = Pt(1)
        _run(p2, e.subheading, italic=True)
    for b in e.bullets:
        bp = doc.add_paragraph(style="List Bullet")
        bp.paragraph_format.space_after = Pt(0)
        _run(bp, b)


def resume_to_docx(r: TailoredResume) -> bytes:
    doc = Document()
    for s in doc.sections:
        s.top_margin = s.bottom_margin = Inches(0.6)
        s.left_margin = s.right_margin = Inches(0.75)
    doc.styles["Normal"].font.name = FONT
    doc.styles["Normal"].font.size = Pt(10.5)

    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h.paragraph_format.space_after = Pt(0)
    _run(h, r.basics.name, bold=True, size=18)
    contact = " | ".join(x for x in (r.basics.email, r.basics.phone, r.basics.location, *r.basics.links) if x)
    if contact:
        c = doc.add_paragraph()
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _run(c, contact, size=10)

    if r.summary:
        _section(doc, "Summary")
        _run(doc.add_paragraph(), r.summary)
    if r.experience:
        _section(doc, "Experience")
        for e in r.experience:
            _entry(doc, e)
    if r.projects:
        _section(doc, "Projects")
        for e in r.projects:
            _entry(doc, e)
    if r.education:
        _section(doc, "Education")
        for e in r.education:
            _entry(doc, e)
    if any(g.items for g in r.skills):
        _section(doc, "Skills")
        for g in r.skills:
            if g.items:
                p = doc.add_paragraph()
                p.paragraph_format.space_after = Pt(0)
                _run(p, f"{g.category}: ", bold=True)
                _run(p, ", ".join(g.items))
    if r.certifications:
        _section(doc, "Certifications")
        for c in r.certifications:
            bp = doc.add_paragraph(style="List Bullet")
            bp.paragraph_format.space_after = Pt(0)
            _run(bp, c)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def letter_to_docx(letter: str, name: str = "") -> bytes:
    doc = Document()
    for s in doc.sections:
        s.left_margin = s.right_margin = Inches(1)
    doc.styles["Normal"].font.name = FONT
    doc.styles["Normal"].font.size = Pt(11)
    for para in letter.split("\n\n"):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(8)
        _run(p, para.strip(), size=11)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()
