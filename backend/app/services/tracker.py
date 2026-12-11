"""CRUD + dashboard aggregation for the application tracker."""
from __future__ import annotations

from collections import Counter
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.orm import Application

STATUSES = ("applied", "oa", "interview", "rejected", "offer")


def create(db: Session, data: dict) -> Application:
    app = Application(**{**data, "date_applied": data.get("date_applied") or date.today()})
    db.add(app)
    db.commit()
    db.refresh(app)
    return app


def list_all(db: Session, status: str | None = None, company: str | None = None) -> list[Application]:
    q = select(Application).order_by(Application.date_applied.desc(), Application.id.desc())
    if status:
        q = q.where(Application.status == status)
    if company:
        q = q.where(Application.company.ilike(f"%{company}%"))
    return list(db.scalars(q))


def get(db: Session, app_id: int) -> Application | None:
    return db.get(Application, app_id)


def update(db: Session, app_id: int, patch: dict) -> Application | None:
    app = db.get(Application, app_id)
    if app is None:
        return None
    for k, v in patch.items():
        if v is not None:
            setattr(app, k, v)
    db.commit()
    db.refresh(app)
    return app


def delete(db: Session, app_id: int) -> bool:
    app = db.get(Application, app_id)
    if app is None:
        return False
    db.delete(app)
    db.commit()
    return True


def dashboard(db: Session) -> dict:
    apps = list(db.scalars(select(Application)))
    by_status = Counter(a.status for a in apps)
    by_month: Counter[str] = Counter()
    for a in apps:
        by_month[a.date_applied.strftime("%Y-%m")] += 1
    timeline = [{"month": m, "count": c} for m, c in sorted(by_month.items())]
    return {
        "total": len(apps),
        "by_status": {s: by_status.get(s, 0) for s in STATUSES},
        "timeline": timeline,
        "recent": [
            {"id": a.id, "company": a.company, "role": a.role, "status": a.status, "date_applied": a.date_applied.isoformat()}
            for a in sorted(apps, key=lambda a: (a.date_applied, a.id), reverse=True)[:5]
        ],
    }
