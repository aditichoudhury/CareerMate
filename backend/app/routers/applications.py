from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models.schemas import ApplicationIn, ApplicationOut, ApplicationPatch
from ..services import tracker
from ..services.auth import require_auth

router = APIRouter(prefix="/api/applications", tags=["applications"], dependencies=[Depends(require_auth)])


@router.get("", response_model=list[ApplicationOut])
def list_applications(status: str | None = None, company: str | None = None, db: Session = Depends(get_db)):
    return tracker.list_all(db, status=status, company=company)


@router.post("", response_model=ApplicationOut)
def create_application(body: ApplicationIn, db: Session = Depends(get_db)):
    return tracker.create(db, body.model_dump())


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    return tracker.dashboard(db)


@router.get("/{app_id}", response_model=ApplicationOut)
def get_application(app_id: int, db: Session = Depends(get_db)):
    app = tracker.get(db, app_id)
    if app is None:
        raise HTTPException(404, "Application not found")
    return app


@router.patch("/{app_id}", response_model=ApplicationOut)
def patch_application(app_id: int, body: ApplicationPatch, db: Session = Depends(get_db)):
    app = tracker.update(db, app_id, body.model_dump(exclude_unset=True))
    if app is None:
        raise HTTPException(404, "Application not found")
    return app


@router.delete("/{app_id}")
def delete_application(app_id: int, db: Session = Depends(get_db)):
    if not tracker.delete(db, app_id):
        raise HTTPException(404, "Application not found")
    return {"ok": True}
