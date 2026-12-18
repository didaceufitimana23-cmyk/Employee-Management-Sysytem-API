"""Penalty management: creation, listing and waiver."""

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.base import PenaltyStatus
from app.models.loan import Loan, Penalty
from app.services import audit_service


def _status_value(status) -> str:
    """Return the string value of a SQLAlchemy enum."""
    return str(status.value if hasattr(status, "value") else status)


def list_penalties(
    db: Session,
    *,
    company_id: int,
    loan_id: int | None = None,
    status: str | None = None,
) -> list[Penalty]:
    """List penalties of a company, optionally filtered by loan or status."""
    query = (
        db.query(Penalty)
        .join(Loan, Loan.loan_id == Penalty.loan_id)
        .filter(Loan.company_id == company_id)
    )
    if loan_id is not None:
        query = query.filter(Penalty.loan_id == loan_id)
    if status is not None:
        query = query.filter(Penalty.status == status)
    return query.order_by(Penalty.penalty_id.desc()).all()


def get_penalty(db: Session, penalty_id: int, *, company_id: int) -> Penalty:
    """Fetch a penalty of a company or raise a 404."""
    penalty = db.get(Penalty, penalty_id)
    if penalty is None or penalty.loan.company_id != company_id:
        raise exceptions.NotFound(detail="Penalty not found")
    return penalty


def create_penalty(
    db: Session,
    *,
    loan_id: int,
    user_id: int,
    amount,
    reason: str | None,
    applied_date,
    schedule_id: int | None = None,
    company_id: int | None = None,
) -> Penalty:
    """Create a manual penalty for a loan (FINANCE)."""
    loan = db.get(Loan, loan_id)
    if loan is None:
        raise exceptions.NotFound(detail="Loan not found")
    if company_id is not None and loan.company_id != company_id:
        raise exceptions.NotFound(detail="Loan not found")

    penalty = Penalty(
        loan_id=loan.loan_id,
        schedule_id=schedule_id,
        amount=amount,
        reason=reason,
        applied_date=applied_date,
        status=PenaltyStatus.UNPAID,
    )
    db.add(penalty)
    db.flush()
    audit_service.log_action(
        db,
        user_id=user_id,
        action="penalty_created",
        table_name="penalty",
        record_id=penalty.penalty_id,
        description=f"Penalty {penalty.penalty_id} created for loan {loan.loan_number}",
    )
    return penalty


def waive_penalty(
    db: Session,
    *,
    penalty_id: int,
    company_id: int,
    status: str,
    reason: str | None,
    user_id: int,
) -> Penalty:
    """Waive a penalty (FINANCE)."""
    penalty = get_penalty(db, penalty_id, company_id=company_id)
    if _status_value(penalty.status) == PenaltyStatus.PAID.value:
        raise exceptions.BusinessRuleError(detail="A paid penalty cannot be waived")
    penalty.status = status
    penalty.reason = reason or penalty.reason
    audit_service.log_action(
        db,
        user_id=user_id,
        action="penalty_waived" if status == PenaltyStatus.WAIVED.value else "penalty_updated",
        table_name="penalty",
        record_id=penalty.penalty_id,
        description=f"Penalty {penalty.penalty_id} status -> {status}",
    )
    return penalty
