from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models.orm import Profile, ResumeVersion
from ..models.schemas import ProfileData, TailorRequest, TailorResponse, VersionSummary
from ..services.ats_checker import check as ats_check
from ..services.auth import require_auth
from ..services.jd_parser import jd_hash, parse_jd
from ..services.llm import get_llm
from ..services.resume_generator import build_resume, generate_cover_letter
from ..services.resume_matcher import ProfileIndex, match

router = APIRouter(prefix="/api/tailor", tags=["tailor"], dependencies=[Depends(require_auth)])


def _profile(db: Session) -> ProfileData:
    row = db.query(Profile).filter_by(user_id="me").one_or_none()
    if row is None or not (row.data.get("basics") or {}).get("name"):
        raise HTTPException(400, "Fill in your master profile (at least your name) before tailoring a resume.")
    return ProfileData(**row.data)


@router.post("", response_model=TailorResponse)
def tailor(body: TailorRequest, db: Session = Depends(get_db)):
    profile_row = db.query(Profile).filter_by(user_id="me").one_or_none()
    profile = _profile(db)
    llm = get_llm(dry_run=body.dry_run)
    jd = parse_jd(body.jd_text, db=db, llm=llm)

    index = ProfileIndex(profile)
    m = match(profile, jd, index=index)
    resume, mode, rejected = build_resume(profile, jd, m, llm, max_bullets=body.max_bullets_per_entry)
    letter = generate_cover_letter(profile, jd, m, body.company, body.role, llm)
    ats = ats_check(resume, jd)

    row = ResumeVersion(
        profile_id=profile_row.id,
        company=body.company or jd.company,
        role=body.role or jd.title,
        jd_text=body.jd_text,
        jd_hash=jd_hash(body.jd_text),
        resume_json=resume.model_dump(),
        cover_letter=letter,
        match_score=m.score,
        matched_keywords=m.matched,
        gaps=m.gaps,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    from ..services.resume_matcher import label_for
    return TailorResponse(
        id=row.id, company=row.company, role=row.role, match_score=m.score, match_label=label_for(m.score),
        matched_keywords=m.matched, gaps=m.gaps, resume=resume, cover_letter=letter,
        ats=ats, rewrite_mode=mode, rejected_rewrites=rejected, created_at=row.created_at,
    )


@router.get("/versions", response_model=list[VersionSummary])
def list_versions(db: Session = Depends(get_db)):
    rows = db.query(ResumeVersion).order_by(ResumeVersion.created_at.desc()).all()
    return [VersionSummary(id=r.id, company=r.company, role=r.role, match_score=r.match_score, created_at=r.created_at) for r in rows]


@router.get("/versions/{version_id}", response_model=TailorResponse)
def get_version(version_id: int, db: Session = Depends(get_db)):
    r = db.get(ResumeVersion, version_id)
    if r is None:
        raise HTTPException(404, "Resume version not found")
    from ..models.schemas import TailoredResume
    from ..services.resume_matcher import label_for
    resume = TailoredResume(**r.resume_json)
    jd = parse_jd(r.jd_text, db=db)  # cached by jd_hash, so this is a cheap lookup / heuristic re-parse
    ats = ats_check(resume, jd)
    return TailorResponse(
        id=r.id, company=r.company, role=r.role, match_score=r.match_score, match_label=label_for(r.match_score),
        matched_keywords=r.matched_keywords, gaps=r.gaps, resume=resume, cover_letter=r.cover_letter, ats=ats,
        rewrite_mode="llm", rejected_rewrites=0, created_at=r.created_at,
    )
