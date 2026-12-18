"""Credit score endpoints: own score, member score (finance/admin) and history."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import (
    get_current_member,
    require_role,
)
from app.models.credit import (
    CreditScoreHistory,
    CreditScoreHistoryRead,
    CreditScoreRead,
)
from app.models.pagination import Page
from app.services import credit_score_service, member_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["CreditScores"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/credit-scores/me", response_model=CreditScoreRead)
def read_my_credit_score(
    db: Session = Depends(get_db),
    member=Depends(get_current_member),
):
    """Return the credit score of the current member (created lazily at 500/MEDIUM)."""
    score = credit_score_service.get_score(db, member.member_id)
    return to_read(score, CreditScoreRead)


@router.get("/credit-scores/me/history", response_model=Page[CreditScoreHistoryRead])
def read_my_credit_score_history(
    db: Session = Depends(get_db),
    member=Depends(get_current_member),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """Return the credit score history of the current member."""
    history = (
        db.query(CreditScoreHistory)
        .filter(CreditScoreHistory.member_id == member.member_id)
        .order_by(CreditScoreHistory.history_id)
        .all()
    )
    return paginate(
        [to_read(row, CreditScoreHistoryRead) for row in history],
        limit=limit,
        offset=offset,
    )


@router.get("/credit-scores/member/{member_id}", response_model=CreditScoreRead)
def read_member_credit_score(
    member_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("FINANCE", "ADMIN")),
):
    """Return the credit score of a member of the caller's company."""
    member_service.get_member(db, member_id, company_id=user.company_id)
    score = credit_score_service.get_score(db, member_id)
    return to_read(score, CreditScoreRead)


@router.get(
    "/credit-scores/member/{member_id}/history",
    response_model=Page[CreditScoreHistoryRead],
)
def read_member_credit_score_history(
    member_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("FINANCE", "ADMIN")),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """Return the credit score history of a member of the caller's company."""
    member_service.get_member(db, member_id, company_id=user.company_id)
    history = (
        db.query(CreditScoreHistory)
        .filter(CreditScoreHistory.member_id == member_id)
        .order_by(CreditScoreHistory.history_id)
        .all()
    )
    return paginate(
        [to_read(row, CreditScoreHistoryRead) for row in history],
        limit=limit,
        offset=offset,
    )
