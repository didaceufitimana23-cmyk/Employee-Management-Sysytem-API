"""Overdue handling and scheduled jobs."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.base import LoanStatus, ScheduleStatus
from app.models.broadcast import BroadcastMessage, BroadcastRecipient
from app.models.company import CompanyLoanRule
from app.models.loan import Loan, LoanStatusHistory, Penalty, RepaymentSchedule
from app.services import credit_score_service


def _status_value(status) -> str:
    """Return the string value of a SQLAlchemy enum."""
    return str(status.value if hasattr(status, "value") else status)


def _quantize(value: Decimal) -> Decimal:
    """Round a Decimal to 2 places using ROUND_HALF_UP."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _punishment_interest(db: Session, loan: Loan) -> Decimal:
    """Return the punishment interest rate percentage of the loan's company rule."""
    rule = (
        db.query(CompanyLoanRule)
        .filter(CompanyLoanRule.company_id == loan.company_id)
        .first()
    )
    if rule is None:
        return Decimal(0)
    return Decimal(str(rule.punishment_interest_pct or 0))


def _write_history(
    db: Session,
    *,
    loan: Loan,
    old_status,
    new_status,
    changed_by: int | None,
    reason: str,
) -> None:
    """Append a loan status history row."""
    history = LoanStatusHistory(
        loan_id=loan.loan_id,
        old_status=old_status.value if hasattr(old_status, "value") else old_status,
        new_status=new_status.value if hasattr(new_status, "value") else new_status,
        changed_by=changed_by,
        reason=reason,
    )
    db.add(history)
    db.flush()


def _member_user_id(db: Session, member_id: int) -> int | None:
    """Return the user id owning a member."""
    from app.models.company import Member

    member = db.get(Member, member_id)
    if member is None:
        return None
    return member.user_id


def _notify_member(
    db: Session,
    *,
    loan: Loan,
    member_user_id: int | None,
    title: str,
    message: str,
) -> None:
    """Send a broadcast notification to a single member."""
    if member_user_id is None:
        return
    broadcast = BroadcastMessage(
        company_id=loan.company_id,
        created_by=member_user_id,
        title=title,
        message=message,
        scheduled_at=None,
        sent_at=None,
    )
    db.add(broadcast)
    db.flush()
    db.add(
        BroadcastRecipient(
            broadcast_id=broadcast.broadcast_id,
            user_id=member_user_id,
            delivery_status="PENDING",
        )
    )


def run_daily_overdue_job(db: Session) -> dict:
    """Run the daily overdue handling.

    For every installment that is past its due date with an outstanding
    balance, mark it OVERDUE, create a penalty and possibly default the loan.
    Already processed installments are skipped, making the job idempotent.
    """
    today = date.today()
    stats = {
        "loans_processed": 0,
        "installments_overdue": 0,
        "penalties_created": 0,
        "loans_defaulted": 0,
    }

    loans = (
        db.query(Loan)
        .filter(Loan.status.in_([LoanStatus.ACTIVE, LoanStatus.PARTIALLY_PAID, LoanStatus.OVERDUE]))
        .all()
    )
    for loan in loans:
        schedules = (
            db.query(RepaymentSchedule)
            .filter(
                RepaymentSchedule.loan_id == loan.loan_id,
                RepaymentSchedule.due_date < today,
                RepaymentSchedule.remaining_amount > 0,
            )
            .order_by(RepaymentSchedule.installment_number)
            .all()
        )

        defaulted = False
        for schedule in schedules:
            if _status_value(schedule.status) == ScheduleStatus.OVERDUE.value:
                continue  # already overdue / handled
            schedule.status = ScheduleStatus.OVERDUE
            penalty_amount = _quantize(
                Decimal(str(schedule.remaining_amount))
                * _punishment_interest(db, loan)
                / Decimal(100)
            )
            penalty = Penalty(
                loan_id=loan.loan_id,
                schedule_id=schedule.schedule_id,
                amount=penalty_amount,
                reason=f"Late payment installment {schedule.installment_number}",
                applied_date=today,
                status="UNPAID",
            )
            db.add(penalty)
            db.flush()
            stats["penalties_created"] += 1
            stats["installments_overdue"] += 1
            credit_score_service.apply_installment_overdue(
                db,
                member_id=loan.member_id,
                loan=loan,
                installment_number=schedule.installment_number,
            )
            _notify_member(
                db,
                loan=loan,
                member_user_id=_member_user_id(db, loan.member_id),
                title=f"Loan {loan.loan_number} overdue",
                message=(
                    f"Installment {schedule.installment_number} of loan {loan.loan_number} is overdue. "
                    f"Please settle the outstanding amount."
                ),
            )
            if (today - schedule.due_date).days > settings.DEFAULT_AFTER_DAYS:
                defaulted = True

        if schedules:
            if _status_value(loan.status) != LoanStatus.OVERDUE.value:
                old_status = _status_value(loan.status)
                loan.status = LoanStatus.OVERDUE
                _write_history(
                    db,
                    loan=loan,
                    old_status=old_status,
                    new_status=LoanStatus.OVERDUE,
                    changed_by=None,
                    reason="Loan overdue",
                )
            stats["loans_processed"] += 1

        if defaulted and _status_value(loan.status) != LoanStatus.DEFAULTED.value:
            old_status = _status_value(loan.status)
            loan.status = LoanStatus.DEFAULTED
            credit_score_service.apply_loan_defaulted(db, member_id=loan.member_id, loan=loan)
            stats["loans_defaulted"] += 1
            _write_history(
                db,
                loan=loan,
                old_status=old_status,
                new_status=LoanStatus.DEFAULTED,
                changed_by=None,
                reason="Loan defaulted",
            )

    return stats
