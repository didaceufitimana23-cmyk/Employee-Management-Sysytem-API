"""Loan endpoints: detail, schedule, history and summary."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core import exceptions
from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.auth import UserAccount
from app.models.company import Member
from app.models.loan import (
    Loan,
    LoanDetailRead,
    LoanRead,
    LoanStatusHistory,
    LoanStatusHistoryRead,
    LoanSummaryRead,
    RepaymentSchedule,
    RepaymentScheduleRead,
)
from app.models.pagination import Page
from app.services import loan_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Loans"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[UserAccount, Depends(get_current_user)]


def _role_name(user: UserAccount) -> str | None:
    return user.role.role_name if user.role is not None else None


def _member_for(user: UserAccount, db: Session) -> Member:
    member = (
        db.query(Member)
        .filter(Member.user_id == user.user_id, Member.company_id == user.company_id)
        .first()
    )
    if member is None:
        raise exceptions.NotFound(detail="Member profile not found")
    return member


def _scoped_loan(db: Session, loan_id: int, user: UserAccount) -> Loan:
    """Fetch a loan inside the caller scope (members only see their own loans)."""
    if _role_name(user) == "MEMBER":
        member = _member_for(user, db)
        loan = db.get(Loan, loan_id)
        if loan is None or loan.member_id != member.member_id:
            raise exceptions.NotFound(detail="Loan not found")
        return loan
    return loan_service.get_loan(db, loan_id, company_id=user.company_id)


@router.get("/loans", response_model=Page[LoanRead])
def list_loans(
    db: DbSession,
    user: CurrentUser,
    status_filter: str | None = Query(default=None, alias="status"),
    member_id: int | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List loans of the caller (member own / company staff)."""
    if _role_name(user) == "MEMBER":
        member = _member_for(user, db)
        loans = loan_service.list_loans(
            db,
            company_id=member.company_id,
            member_id=member.member_id,
            status=status_filter,
        )
    else:
        loans = loan_service.list_loans(
            db,
            company_id=user.company_id,
            member_id=member_id,
            status=status_filter,
        )
    return paginate(
        [to_read(loan, LoanRead) for loan in loans], limit=limit, offset=offset
    )


@router.get("/loans/{loan_id}", response_model=LoanDetailRead)
def get_loan(loan_id: int, db: DbSession, user: CurrentUser):
    """Fetch a loan detail with its repayment schedule and penalties."""
    loan = _scoped_loan(db, loan_id, user)
    return to_read(loan, LoanDetailRead)


@router.get("/loans/{loan_id}/schedule", response_model=list[RepaymentScheduleRead])
def get_loan_schedule(loan_id: int, db: DbSession, user: CurrentUser):
    """Fetch the repayment schedule of a loan."""
    loan = _scoped_loan(db, loan_id, user)
    schedules = (
        db.query(RepaymentSchedule)
        .filter(RepaymentSchedule.loan_id == loan.loan_id)
        .order_by(RepaymentSchedule.installment_number)
        .all()
    )
    return [to_read(schedule, RepaymentScheduleRead) for schedule in schedules]


@router.get("/loans/{loan_id}/history", response_model=list[LoanStatusHistoryRead])
def get_loan_history(loan_id: int, db: DbSession, user: CurrentUser):
    """Fetch the status history of a loan."""
    loan = _scoped_loan(db, loan_id, user)
    history = (
        db.query(LoanStatusHistory)
        .filter(LoanStatusHistory.loan_id == loan.loan_id)
        .order_by(LoanStatusHistory.history_id)
        .all()
    )
    return [to_read(row, LoanStatusHistoryRead) for row in history]


@router.get("/loans/{loan_id}/summary", response_model=LoanSummaryRead)
def get_loan_summary(loan_id: int, db: DbSession, user: CurrentUser):
    """Return outstanding amounts and the next due date of a loan."""
    loan = _scoped_loan(db, loan_id, user)
    summary = loan_service.get_loan_summary(db, loan)
    return LoanSummaryRead(**summary)
