"""Penalty endpoints: list, manual create and waiver."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import require_role
from app.models.loan import PenaltyCreate, PenaltyRead, PenaltyStatusUpdate
from app.models.pagination import Page
from app.services import penalty_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Penalties"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/penalties", response_model=Page[PenaltyRead])
def list_penalties(
    db: Session = Depends(get_db),
    user=Depends(require_role("FINANCE", "ADMIN")),
    loan_id: int | None = None,
    status: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List penalties (finance/admin), optionally filtered by loan or status."""
    penalties = penalty_service.list_penalties(
        db, company_id=user.company_id, loan_id=loan_id, status=status
    )
    return paginate(
        [to_read(penalty, PenaltyRead) for penalty in penalties],
        limit=limit,
        offset=offset,
    )


@router.post("/penalties", response_model=PenaltyRead, status_code=status.HTTP_201_CREATED)
def create_penalty(
    data: PenaltyCreate,
    db: Session = Depends(get_db),
    user=Depends(require_role("FINANCE", "ADMIN")),
):
    """Create a manual penalty for a loan (finance)."""
    penalty = penalty_service.create_penalty(
        db,
        loan_id=data.loan_id,
        user_id=user.user_id,
        amount=data.amount,
        reason=data.reason,
        applied_date=data.applied_date,
        schedule_id=data.schedule_id,
        company_id=user.company_id,
    )
    return to_read(penalty, PenaltyRead)


@router.patch("/penalties/{penalty_id}", response_model=PenaltyRead)
def waive_penalty(
    penalty_id: int,
    data: PenaltyStatusUpdate,
    db: Session = Depends(get_db),
    user=Depends(require_role("FINANCE", "ADMIN")),
):
    """Waive a penalty (finance)."""
    penalty = penalty_service.waive_penalty(
        db,
        penalty_id=penalty_id,
        company_id=user.company_id,
        status=data.status.value if hasattr(data.status, "value") else data.status,
        reason=data.reason,
        user_id=user.user_id,
    )
    return to_read(penalty, PenaltyRead)
