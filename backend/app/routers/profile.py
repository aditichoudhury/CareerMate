from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..models.orm import Profile
from ..models.schemas import ProfileData
from ..services.auth import require_auth

router = APIRouter(prefix="/api/profile", tags=["profile"], dependencies=[Depends(require_auth)])


def _get_or_create(db: Session) -> Profile:
    row = db.query(Profile).filter_by(user_id="me").one_or_none()
    if row is None:
        row = Profile(user_id="me", data=ProfileData().model_dump())
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


@router.get("", response_model=ProfileData)
def get_profile(db: Session = Depends(get_db)):
    return _get_or_create(db).data


@router.put("", response_model=ProfileData)
def put_profile(body: ProfileData, db: Session = Depends(get_db)):
    row = _get_or_create(db)
    row.data = body.model_dump()
    db.commit()
    return row.data
