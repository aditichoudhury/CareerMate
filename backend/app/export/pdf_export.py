"""PDF export with reportlab. Single column, Helvetica, selectable text."""
from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from ..models.schemas import TailoredResume

BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=9.8, leading=12.2)
NAME = ParagraphStyle("name", parent=BODY, fontName="Helvetica-Bold", fontSize=18, leading=21, alignment=TA_CENTER)
CONTACT = ParagraphStyle("contact", parent=BODY, alignment=TA_CENTER, fontSize=9.5)
SEC = ParagraphStyle("sec", parent=BODY, fontName="Helvetica-Bold", fontSize=10.8, spaceBefore=8, spaceAfter=2)
ENTRY = ParagraphStyle("entry", parent=BODY, fontName="Helvetica-Bold")
SUB = ParagraphStyle("sub", parent=BODY, fontName="Helvetica-Oblique")


def _p(text, style=BODY):
    return Paragraph(escape(text), style)


def _bullets(items):
    return ListFlowable(
        [ListItem(_p(b), leftIndent=12) for b in items],
        bulletType="bullet", start="•", leftIndent=12, bulletFontSize=8,
    )


def resume_to_pdf(r: TailoredResume) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=LETTER, leftMargin=0.75 * inch, rightMargin=0.75 * inch,
        topMargin=0.6 * inch, bottomMargin=0.6 * inch, title=f"{r.basics.name} - Resume", author=r.basics.name,
    )
    f = [_p(r.basics.name, NAME)]
    contact = " | ".join(x for x in (r.basics.email, r.basics.phone, r.basics.location, *r.basics.links) if x)
    if contact:
        f.append(_p(contact, CONTACT))
    if r.summary:
        f += [_p("SUMMARY", SEC), _p(r.summary)]

    def entries(title, items):
        if not items:
            return
        f.append(_p(title, SEC))
        for e in items:
            f.append(_p(e.heading + (f"  |  {e.dates}" if e.dates else ""), ENTRY))
            if e.subheading:
                f.append(_p(e.subheading, SUB))
            if e.bullets:
                f.append(_bullets(e.bullets))
            f.append(Spacer(1, 3))

    entries("EXPERIENCE", r.experience)
    entries("PROJECTS", r.projects)
    entries("EDUCATION", r.education)
    if any(g.items for g in r.skills):
        f.append(_p("SKILLS", SEC))
        for g in r.skills:
            if g.items:
                f.append(Paragraph(f"<b>{escape(g.category)}:</b> {escape(', '.join(g.items))}", BODY))
    if r.certifications:
        f += [_p("CERTIFICATIONS", SEC), _bullets(r.certifications)]
    doc.build(f)
    return buf.getvalue()


def letter_to_pdf(letter: str, name: str = "") -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=LETTER, leftMargin=inch, rightMargin=inch, topMargin=inch,
                            bottomMargin=inch, title=f"{name} - Cover Letter", author=name)
    style = ParagraphStyle("letter", parent=BODY, fontSize=11, leading=15, spaceAfter=8)
    flow = []
    for para in letter.split("\n\n"):
        flow.append(Paragraph(escape(para.strip()).replace("\n", "<br/>"), style))
    doc.build(flow)
    return buf.getvalue()
