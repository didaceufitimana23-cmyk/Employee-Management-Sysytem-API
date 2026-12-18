"""Payment (repayment proof) submission, review, allocation and cancellation."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.auth import UserAccount
from app.models.base import (
    CollateralStatus,
    Direction,
    LoanStatus,
    PaymentStatus,
    PenaltyStatus,
    ScheduleStatus,
    TransactionStatus,
    TransactionType,
)
from app.models.company import BankAccount, CompanyLoanRule, Member
from app.models.loan import (
    Collateral,
    Loan,
    LoanStatusHistory,
    Penalty,
    RepaymentSchedule,
)
from app.models.payment import BankTransaction, FinancialTransaction, Payment
from app.services import (
    audit_service,
    credit_score_service,
    pin_service,
    reference_service,
)

ZERO = Decimal("0.00")


def _dec(value) -> Decimal:
    """Convert a possibly Decimal/float/int DB value to Decimal."""
    return Decimal(str(value)) if value is not None else Decimal(0)


def _status_value(status) -> str:
    """Return the string value of a SQLAlchemy enum."""
    return str(status.value if hasattr(status, "value") else status)


def get_payment(db: Session, payment_id: int, *, company_id: int) -> Payment:
    """Fetch a payment of a company or raise a 404."""
    payment = db.get(Payment, payment_id)
    if payment is None or payment.loan.company_id != company_id:
        raise exceptions.NotFound(detail="Payment not found")
    return payment


def list_payments(
    db: Session,
    *,
    company_id: int,
    status: str | None = None,
    member_id: int | None = None,
    loan_id: int | None = None,
) -> list[Payment]:
    """List payments of a company, optionally filtered."""
    query = (
        db.query(Payment)
        .join(Loan, Loan.loan_id == Payment.loan_id)
        .filter(Loan.company_id == company_id)
    )
    if status is not None:
        query = query.filter(Payment.status == status)
    if member_id is not None:
        query = query.filter(Payment.member_id == member_id)
    if loan_id is not None:
        query = query.filter(Payment.loan_id == loan_id)
    return query.order_by(Payment.created_at.desc()).all()


def _outstanding_amount(db: Session, loan: Loan) -> Decimal:
    """Outstanding amount = unpaid installments + unpaid penalties."""
    unpaid_schedules = (
        db.query(RepaymentSchedule)
        .filter(
            RepaymentSchedule.loan_id == loan.loan_id,
            RepaymentSchedule.status != ScheduleStatus.PAID,
        )
        .all()
    )
    outstanding = sum((_dec(row.remaining_amount) for row in unpaid_schedules), ZERO)
    unpaid_penalties = (
        db.query(Penalty)
        .filter(Penalty.loan_id == loan.loan_id, Penalty.status == PenaltyStatus.UNPAID)
        .all()
    )
    for penalty in unpaid_penalties:
        outstanding += _dec(penalty.amount)
    return outstanding


def create_payment(
    db: Session,
    *,
    user_id: int,
    member_id: int,
    loan_id: int,
    schedule_id: int | None,
    payment_method_id: int | None,
    amount,
    proof_document: str,
    transaction_reference: str | None,
) -> Payment:
    """Member submits a repayment payment proof."""
    loan = db.get(Loan, loan_id)
    if loan is None or loan.member_id != member_id:
        raise exceptions.NotFound(detail="Loan not found")
    if _status_value(loan.status) in {
        LoanStatus.COMPLETED.value,
        LoanStatus.CANCELLED.value,
    }:
        raise exceptions.BusinessRuleError(detail="Loan is closed and cannot receive payments")

    if schedule_id is not None:
        schedule = db.get(RepaymentSchedule, schedule_id)
        if schedule is None or schedule.loan_id != loan.loan_id:
            raise exceptions.NotFound(detail="Repayment schedule not found")

    payment_amount = _dec(amount)
    if payment_amount <= 0:
        raise exceptions.BusinessRuleError(detail="Payment amount must be greater than zero")
    if payment_amount > _outstanding_amount(db, loan):
        raise exceptions.BusinessRuleError(detail="Payment exceeds the outstanding loan amount")

    payment = Payment(
        loan_id=loan.loan_id,
        schedule_id=schedule_id,
        member_id=member_id,
        payment_method_id=payment_method_id,
        amount=payment_amount,
        proof_document=proof_document,
        status=PaymentStatus.PENDING,
        transaction_reference=transaction_reference,
    )
    db.add(payment)
    db.flush()
    return payment


def cancel_payment(
    db: Session,
    *,
    payment_id: int,
    user_id: int,
    company_id: int,
) -> Payment:
    """Member cancels their own payment while it is still PENDING."""
    payment = get_payment(db, payment_id, company_id=company_id)
    member = db.get(Member, payment.member_id)
    if member is None or member.user_id != user_id:
        raise exceptions.Forbidden(detail="You can only cancel your own payments")
    if _status_value(payment.status) != PaymentStatus.PENDING.value:
        raise exceptions.BusinessRuleError(detail="Only pending payments can be cancelled")
    payment.status = PaymentStatus.CANCELLED
    db.flush()
    return payment


def review_payment(
    db: Session,
    *,
    payment_id: int,
    company_id: int,
    reviewer_user_id: int,
    decision_status: str,
    rejection_reason: str | None,
    pin: str,
) -> Payment:
    """FINANCE approves (with PIN) or rejects a payment proof."""
    payment = get_payment(db, payment_id, company_id=company_id)
    loan = db.get(Loan, payment.loan_id)
    if loan is None or loan.company_id != company_id:
        raise exceptions.NotFound(detail="Loan not found")
    if _status_value(payment.status) != PaymentStatus.PENDING.value:
        raise exceptions.BusinessRuleError(detail="Only pending payments can be reviewed")

    reviewer = db.get(UserAccount, reviewer_user_id)
    if reviewer is None or reviewer.company_id != company_id:
        raise exceptions.NotFound(detail="User not found")

    if decision_status == PaymentStatus.APPROVED.value:
        pin_service.verify_pin(db, reviewer, pin)
        payment.payment_date = datetime.now(UTC)
        _execute_approval(db, payment=payment, loan=loan, reviewer=reviewer)
        payment.status = PaymentStatus.APPROVED
        payment.approved_by = reviewer.user_id
        payment.rejection_reason = None
        audit_service.log_action(
            db,
            user_id=reviewer.user_id,
            action="payment_approved",
            table_name="payment",
            record_id=payment.payment_id,
            description=f"Payment {payment.payment_id} approved for loan {loan.loan_number}",
        )
        db.flush()
        return payment

    if decision_status == PaymentStatus.REJECTED.value:
        if not rejection_reason:
            raise exceptions.BusinessRuleError(detail="Rejection reason is required")
        payment.status = PaymentStatus.REJECTED
        payment.rejection_reason = rejection_reason
        payment.approved_by = reviewer.user_id
        audit_service.log_action(
            db,
            user_id=reviewer.user_id,
            action="payment_rejected",
            table_name="payment",
            record_id=payment.payment_id,
            description=f"Payment {payment.payment_id} rejected",
        )
        db.flush()
        return payment

    raise exceptions.BusinessRuleError(detail="Unsupported payment decision")


def _execute_approval(
    db: Session,
    *,
    payment: Payment,
    loan: Loan,
    reviewer: UserAccount,
) -> None:
    """Atomically allocate a payment, post the financial transaction and update the loan."""
    old_loan_status = _status_value(loan.status)
    remaining = _dec(payment.amount)

    penalties = (
        db.query(Penalty)
        .filter(Penalty.loan_id == loan.loan_id, Penalty.status == PenaltyStatus.UNPAID)
        .order_by(Penalty.applied_date, Penalty.penalty_id)
        .all()
    )
    for penalty in penalties:
        if remaining <= 0:
            break
        applied = min(_dec(penalty.amount), remaining)
        if applied >= _dec(penalty.amount):
            penalty.status = PenaltyStatus.PAID
        remaining -= applied

    if payment.schedule_id is not None:
        schedule = db.get(RepaymentSchedule, payment.schedule_id)
        targets = [schedule] if schedule is not None and schedule.loan_id == loan.loan_id else []
    else:
        targets = (
            db.query(RepaymentSchedule)
            .filter(
                RepaymentSchedule.loan_id == loan.loan_id,
                RepaymentSchedule.remaining_amount > 0,
            )
            .order_by(RepaymentSchedule.installment_number)
            .all()
        )

    allocated_to_schedule = False
    late = False
    paid_installments = 0
    payment_day = payment.payment_date.date() if payment.payment_date else datetime.now(UTC).date()
    for schedule in targets:
        if remaining <= 0:
            break
        applied = min(_dec(schedule.remaining_amount), remaining)
        schedule.amount_paid = _dec(schedule.amount_paid) + applied
        schedule.remaining_amount = _dec(schedule.remaining_amount) - applied
        if _dec(schedule.remaining_amount) <= 0:
            schedule.status = ScheduleStatus.PAID
            paid_installments += 1
        else:
            schedule.status = ScheduleStatus.PARTIAL
        if schedule.due_date < payment_day:
            late = True
        remaining -= applied
        allocated_to_schedule = True

    transaction_type = (
        TransactionType.LOAN_REPAYMENT
        if allocated_to_schedule
        else TransactionType.PENALTY_PAYMENT
    )
    rule = (
        db.query(CompanyLoanRule)
        .filter(CompanyLoanRule.company_id == loan.company_id)
        .first()
    )
    if rule is None or rule.payment_bank_account_id is None:
        raise exceptions.BusinessRuleError(detail="Company loan rule has no payment bank account")

    transaction = FinancialTransaction(
        loan_id=loan.loan_id,
        bank_account_id=rule.payment_bank_account_id,
        initiated_by=reviewer.user_id,
        approved_by=reviewer.user_id,
        approved_at=datetime.now(UTC),
        transaction_type=transaction_type,
        direction=Direction.CREDIT,
        amount=_dec(payment.amount),
        transaction_reference=payment.transaction_reference
        or reference_service.generate_payment_reference(db),
        status=TransactionStatus.COMPLETED,
        completed_at=datetime.now(UTC),
        reason=(
            "Loan repayment"
            if transaction_type == TransactionType.LOAN_REPAYMENT
            else "Penalty repayment"
        ),
    )
    db.add(transaction)
    db.flush()

    bank_account = db.get(BankAccount, rule.payment_bank_account_id)
    if bank_account is None:
        raise exceptions.NotFound(detail="Bank account not found")
    balance_before = _dec(bank_account.current_balance)
    db.add(
        BankTransaction(
            bank_account_id=rule.payment_bank_account_id,
            financial_transaction_id=transaction.transaction_id,
            transaction_type=transaction_type.value,
            direction=Direction.CREDIT,
            amount=_dec(payment.amount),
            balance_before=balance_before,
            balance_after=balance_before + _dec(payment.amount),
            transaction_reference=transaction.transaction_reference,
            transaction_date=datetime.now(UTC),
            description=f"Repayment for loan {loan.loan_number}",
        )
    )
    db.flush()

    schedules = (
        db.query(RepaymentSchedule)
        .filter(RepaymentSchedule.loan_id == loan.loan_id)
        .all()
    )
    all_schedules_paid = all(
        _status_value(schedule.status) == ScheduleStatus.PAID.value for schedule in schedules
    )
    all_penalties = db.query(Penalty).filter(Penalty.loan_id == loan.loan_id).all()
    all_penalties_settled = all(
        _status_value(penalty.status) in {PenaltyStatus.PAID.value, PenaltyStatus.WAIVED.value}
        for penalty in all_penalties
    )

    if all_schedules_paid and all_penalties_settled:
        loan.status = LoanStatus.COMPLETED
        for collateral in (
            db.query(Collateral)
            .filter(Collateral.application_id == loan.application_id)
            .all()
        ):
            if _status_value(collateral.status) == CollateralStatus.HELD.value:
                collateral.status = CollateralStatus.RELEASED
        db.add(
            LoanStatusHistory(
                loan_id=loan.loan_id,
                old_status=old_loan_status,
                new_status=LoanStatus.COMPLETED.value,
                changed_by=reviewer.user_id,
                reason="Loan fully repaid",
            )
        )
        had_overdue = (
            db.query(LoanStatusHistory)
            .filter(
                LoanStatusHistory.loan_id == loan.loan_id,
                LoanStatusHistory.new_status == LoanStatus.OVERDUE.value,
            )
            .first()
            is not None
        )
        if not had_overdue:
            credit_score_service.apply_loan_completed(
                db, member_id=loan.member_id, loan=loan
            )
    elif allocated_to_schedule and old_loan_status == LoanStatus.ACTIVE.value:
        loan.status = LoanStatus.PARTIALLY_PAID
        db.add(
            LoanStatusHistory(
                loan_id=loan.loan_id,
                old_status=old_loan_status,
                new_status=LoanStatus.PARTIALLY_PAID.value,
                changed_by=reviewer.user_id,
                reason="Partial repayment",
            )
        )

    credit_score_service.recalculate_after_repayment(
        db,
        loan=loan,
        payment=payment,
        late=late,
        paid_installments=paid_installments,
    )
