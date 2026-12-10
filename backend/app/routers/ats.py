from fastapi import APIRouter, Depends

from ..models.schemas import ATSReport, TailoredResume
from ..services.ats_checker import check
from ..services.auth import require_auth

router = APIRouter(prefix="/api/ats", tags=["ats"], dependencies=[Depends(require_auth)])


@router.post("/check", response_model=ATSReport)
def ats_check_endpoint(resume: TailoredResume):
    return check(resume)
