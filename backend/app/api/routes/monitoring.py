from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database import get_db
from app.schemas.monitoring import LogListOut, MonitoringSummary
from app.services import monitoring_service

# Every endpoint in this router is admin only
router = APIRouter(dependencies=[Depends(require_admin)])

StatusFilter = Literal[
    "failures", "success", "needs_info", "needs_confirmation", "rejected", "error", "timeout", "skipped"
]


@router.get("/summary", response_model=MonitoringSummary, summary="Agent statistics")
def summary(hours: int = Query(24, ge=1, le=720), db: Session = Depends(get_db)):
    return monitoring_service.get_summary(db, hours)


@router.get("/logs", response_model=LogListOut, summary="Agent logs")
def logs(
    hours: int = Query(24, ge=1, le=720),
    status: StatusFilter | None = Query(None, description="'failures' means error or timeout"),
    agent: str | None = Query(None, max_length=30),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return monitoring_service.list_logs(db, hours, status, agent, page, page_size)