"""Credit score tracking: lazy creation, updates, history and risk level mapping."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.constants import (
    CREDIT_INITIAL_SCORE,
    CREDIT_INSTALLMENT_OVERDUE,
    CREDIT_LATE_PAYMENT_APPROVED,
    CREDIT_LOAN_COMPLETED_NO_OVERDUE,
    CREDIT_LOAN_DEFAULTED,
    CREDIT_ON_TIME_INSTALLMENT_PAID,
    risk_level_for_score,
)
from app.models.credit import CreditScore, CreditScoreHistory
from app.models.loan import Loan


def _now() -> datetime:
    """Timezone aware current timestamp."""
    return datetime.now(UTC)


def get_score(db: Session, member_id: int) -> CreditScore:
    """Return the credit score of a member, creating the initial row lazily."""
    score = db.query(CreditScore).filter(CreditScore.member_id == member_id).first()
    if score is not None:
        return score
    initial = CreditScore(
        member_id=member_id,
        score=CREDIT_INITIAL_SCORE,
        risk_level=risk_level_for_score(CREDIT_INITIAL_SCORE),
    )
    db.add(initial)
    db.flush()
    return initial


def _write_history(
    db: Session,
    *,
    member_id: int,
    loan_id: int | None,
    previous_score: int,
    new_score: int,
    reason: str,
) -> None:
    """Persist a credit score history row."""
    history = CreditScoreHistory(
        member_id=member_id,
        loan_id=loan_id,
        previous_score=previous_score,
        score=new_score,
        score_change=new_score - previous_score,
        reason=reason,
    )
    db.add(history)
    db.flush()


def _apply(
    db: Session,
    *,
    member_id: int,
    loan_id: int | None,
    new_score: int,
    reason: str,
) -> CreditScore:
    """Write an updated score + history row, clamped to the 0..1000 range."""
    score = get_score(db, member_id)
    previous_score = score.score
    clamped = max(0, min(1000, new_score))
    score.score = clamped
    score.risk_level = risk_level_for_score(clamped)
    score.calculated_at = _now()
    db.flush()
    _write_history(
        db,
        member_id=member_id,
        loan_id=loan_id,
        previous_score=previous_score,
        new_score=clamped,
        reason=reason,
    )
    return score


def recalculate_after_repayment(
    db: Session,
    *,
    loan: Loan,
    payment,
    late: bool = False,
    paid_installments: int = 1,
) -> CreditScore:
    """Recalculate the credit score after an approved repayment.

    ``paid_installments`` is the number of installments that became fully paid
    with this payment; each on-time installment earns the configured bonus.
    """
    score = get_score(db, loan.member_id)
    if late:
        new_score = max(0, min(1000, score.score + CREDIT_LATE_PAYMENT_APPROVED))
        reason = f"Late payment approved for loan {loan.loan_number}"
    else:
        delta = CREDIT_ON_TIME_INSTALLMENT_PAID * max(0, paid_installments)
        new_score = max(0, min(1000, score.score + delta))
        reason = f"On-time installment paid for loan {loan.loan_number}"
    return _apply(
        db,
        member_id=loan.member_id,
        loan_id=loan.loan_id,
        new_score=new_score,
        reason=reason,
    )


def apply_loan_completed(db: Session, *, member_id: int, loan: Loan) -> CreditScore:
    """Reward a member whose loan was completed without ever going overdue."""
    return _apply(
        db,
        member_id=member_id,
        loan_id=loan.loan_id,
        new_score=get_score(db, member_id).score + CREDIT_LOAN_COMPLETED_NO_OVERDUE,
        reason=f"Loan completed without overdue: {loan.loan_number}",
    )


def apply_loan_defaulted(db: Session, *, member_id: int, loan: Loan) -> CreditScore:
    """Penalise a member whose loan defaulted."""
    return _apply(
        db,
        member_id=member_id,
        loan_id=loan.loan_id,
        new_score=get_score(db, member_id).score + CREDIT_LOAN_DEFAULTED,
        reason=f"Loan defaulted: {loan.loan_number}",
    )


def apply_installment_overdue(db: Session, *, member_id: int, loan: Loan, installment_number: int) -> CreditScore:
    """Penalise a member whose installment became overdue."""
    return _apply(
        db,
        member_id=member_id,
        loan_id=loan.loan_id,
        new_score=get_score(db, member_id).score + CREDIT_INSTALLMENT_OVERDUE,
        reason=f"Installment {installment_number} overdue: {loan.loan_number}",
    )
