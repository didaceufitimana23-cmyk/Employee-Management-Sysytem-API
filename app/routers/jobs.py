"""Background job endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import require_role
from app.services import job_service

router = APIRouter(prefix="/api", tags=["Jobs"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("/jobs/overdue")
def run_overdue_job(
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN", "SUPER_ADMIN")),
):
    """Run the daily overdue handling job (idempotent per day)."""
    result = job_service.run_daily_overdue_job(db)
    return result
