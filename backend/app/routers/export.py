from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..export.docx_export import letter_to_docx, resume_to_docx
from ..export.pdf_export import letter_to_pdf, resume_to_pdf
from ..models.orm import ResumeVersion
from ..models.schemas import TailoredResume
from ..services.auth import require_auth

router = APIRouter(prefix="/api/export", tags=["export"], dependencies=[Depends(require_auth)])

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _version(db: Session, version_id: int) -> ResumeVersion:
    r = db.get(ResumeVersion, version_id)
    if r is None:
        raise HTTPException(404, "Resume version not found")
    return r


def _slug(*parts: str) -> str:
    s = "_".join(p for p in parts if p).strip() or "resume"
    return "".join(c for c in s if c.isalnum() or c in "_-")[:80]


@router.get("/resume/{version_id}.pdf")
def resume_pdf(version_id: int, db: Session = Depends(get_db)):
    r = _version(db, version_id)
    data = resume_to_pdf(TailoredResume(**r.resume_json))
    name = _slug(r.company, r.role, "resume")
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'})


@router.get("/resume/{version_id}.docx")
def resume_docx(version_id: int, db: Session = Depends(get_db)):
    r = _version(db, version_id)
    data = resume_to_docx(TailoredResume(**r.resume_json))
    name = _slug(r.company, r.role, "resume")
    return Response(data, media_type=DOCX_MIME, headers={"Content-Disposition": f'attachment; filename="{name}.docx"'})


@router.get("/cover-letter/{version_id}.pdf")
def letter_pdf(version_id: int, db: Session = Depends(get_db)):
    r = _version(db, version_id)
    data = letter_to_pdf(r.cover_letter, TailoredResume(**r.resume_json).basics.name)
    name = _slug(r.company, r.role, "cover_letter")
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'})


@router.get("/cover-letter/{version_id}.docx")
def letter_docx(version_id: int, db: Session = Depends(get_db)):
    r = _version(db, version_id)
    data = letter_to_docx(r.cover_letter, TailoredResume(**r.resume_json).basics.name)
    name = _slug(r.company, r.role, "cover_letter")
    return Response(data, media_type=DOCX_MIME, headers={"Content-Disposition": f'attachment; filename="{name}.docx"'})
