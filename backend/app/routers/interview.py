from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models.orm import InterviewSession
from ..models.schemas import (
    EvaluateRequest,
    Feedback,
    IngestText,
    Question,
    QuestionRequest,
    SessionIn,
    SessionOut,
)
from ..services.auth import require_auth
from ..services.interview_bot import evaluate_answer, generate_questions
from ..services.interview_kb import ingest_text
from ..services.jd_parser import parse_jd
from ..services.llm import get_llm

router = APIRouter(prefix="/api/interview", tags=["interview"], dependencies=[Depends(require_auth)])


@router.post("/ingest")
def ingest(body: IngestText, db: Session = Depends(get_db)):
    doc = ingest_text(db, body.text, body.company, body.role, body.source)
    if doc is None:
        return {"ok": True, "duplicate": True}
    return {"ok": True, "duplicate": False, "id": doc.id}


@router.post("/questions", response_model=list[Question])
def questions(body: QuestionRequest, db: Session = Depends(get_db)):
    llm = get_llm()
    jd = parse_jd(body.jd_text, db=db, llm=llm)
    qs, _used_fallback = generate_questions(db, jd, body.company or jd.company, body.role or jd.title, body.count, llm)
    return qs


@router.post("/evaluate", response_model=Feedback)
def evaluate(body: EvaluateRequest):
    llm = get_llm()
    return evaluate_answer(body.question, body.answer, body.category, body.jd_text, llm)


@router.post("/sessions", response_model=SessionOut)
def save_session(body: SessionIn, db: Session = Depends(get_db)):
    scores = [qa.get("feedback", {}).get("overall", 0) for qa in body.qa if isinstance(qa.get("feedback"), dict)]
    overall = round(sum(scores) / len(scores), 1) if scores else 0.0
    row = InterviewSession(
        application_id=body.application_id, company=body.company, role=body.role, qa=body.qa, overall_score=overall,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(application_id: int | None = None, db: Session = Depends(get_db)):
    q = db.query(InterviewSession)
    if application_id is not None:
        q = q.filter_by(application_id=application_id)
    return q.order_by(InterviewSession.created_at.desc()).all()


@router.get("/sessions/{session_id}", response_model=SessionOut)
def get_session(session_id: int, db: Session = Depends(get_db)):
    row = db.get(InterviewSession, session_id)
    if row is None:
        raise HTTPException(404, "Session not found")
    return row
