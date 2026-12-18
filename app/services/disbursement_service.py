"""Loan disbursement: FINANCE initiates, ADMIN approves and the money moves."""

from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.auth import UserAccount
from app.models.base import Direction, LoanStatus, TransactionStatus, TransactionType
from app.models.company import BankAccount
from app.models.loan import Loan, LoanStatusHistory
from app.models.payment import BankTransaction, FinancialTransaction
from app.services import audit_service, pin_service, reference_service, schedule_service


def get_loan(db: Session, loan_id: int, *, company_id: int) -> Loan:
    """Fetch a loan of a company or raise a 404."""
    loan = db.get(Loan, loan_id)
    if loan is None or loan.company_id != company_id:
        raise exceptions.NotFound(detail="Loan not found")
    return loan


def get_disbursement(db: Session, *, loan_id: int) -> FinancialTransaction | None:
    """Fetch the disbursement (financial transaction) of a loan, if any."""
    return (
        db.query(FinancialTransaction)
        .filter(
            FinancialTransaction.loan_id == loan_id,
            FinancialTransaction.transaction_type == TransactionType.LOAN_DISBURSEMENT,
        )
        .order_by(FinancialTransaction.transaction_id.desc())
        .first()
    )


def _get_user(db: Session, user_id: int) -> UserAccount:
    user = db.get(UserAccount, user_id)
    if user is None:
        raise exceptions.NotFound(detail="User not found")
    return user


def _add_months(base: date, months: int) -> date:
    """Add calendar months to a date."""
    index = base.month - 1 + months
    year = base.year + index // 12
    month = (index % 12) + 1
    days_in_month = [31, 29 if _is_leap(year) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]
    return date(year, month, min(base.day, days_in_month))


def _is_leap(year: int) -> bool:
    """Return True when the year is a leap year."""
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def _term_months(loan: Loan) -> int:
    """Term expressed in months for the maturity date computation."""
    unit = str(loan.term_unit.value if hasattr(loan.term_unit, "value") else loan.term_unit)
    if unit == "DAY":
        return max(1, round(loan.loan_term / 30))
    if unit == "WEEK":
        return max(1, round(loan.loan_term / 4.345))
    if unit == "YEAR":
        return loan.loan_term * 12
    return loan.loan_term


def _lock_bank_account(db: Session, bank_account_id: int) -> BankAccount:
    """Lock and return a bank account row for the duration of the transaction."""
    account = (
        db.query(BankAccount)
        .filter(BankAccount.bank_account_id == bank_account_id)
        .with_for_update()
        .first()
    )
    if account is None:
        raise exceptions.NotFound(detail="Company bank account not found")
    return account


def initiate_disbursement(
    db: Session,
    *,
    loan_id: int,
    user_id: int,
    company_id: int,
    finance_user_id: int,
    pin: str,
    transaction_reference: str | None = None,
) -> FinancialTransaction:
    """FINANCE initiates a loan disbursement (requires the transaction PIN)."""
    loan = get_loan(db, loan_id, company_id=company_id)
    if loan.status != LoanStatus.APPROVED:
        raise exceptions.BusinessRuleError(detail="Only approved loans can be disbursed")

    existing = get_disbursement(db, loan_id=loan_id)
    if existing is not None and existing.status not in {
        TransactionStatus.REJECTED,
        TransactionStatus.FAILED,
    }:
        raise exceptions.Conflict(detail="A disbursement already exists for this loan")

    pin_service.verify_pin(db, _get_user(db, finance_user_id), pin)

    account = (
        db.query(BankAccount)
        .filter(BankAccount.company_id == company_id)
        .order_by(BankAccount.bank_account_id)
        .first()
    )
    if account is None:
        raise exceptions.NotFound(detail="Company bank account not found")

    amount = Decimal(str(loan.principal_amount))
    if amount > Decimal(str(account.current_balance)):
        raise exceptions.Conflict(detail="Insufficient bank account balance")

    transaction = FinancialTransaction(
        loan_id=loan.loan_id,
        bank_account_id=account.bank_account_id,
        initiated_by=finance_user_id,
        transaction_type=TransactionType.LOAN_DISBURSEMENT,
        direction=Direction.DEBIT,
        amount=amount,
        transaction_reference=transaction_reference
        or reference_service.generate_transaction_reference(db, "DSB"),
        status=TransactionStatus.PENDING,
        reason="Loan disbursement",
    )
    db.add(transaction)
    db.flush()
    audit_service.log_action(
        db,
        user_id=user_id,
        action="disbursement_initiated",
        table_name="financial_transaction",
        record_id=transaction.transaction_id,
        description=f"Disbursement initiated for loan {loan.loan_number}",
    )
    return transaction


def review_disbursement(
    db: Session,
    *,
    loan_id: int,
    company_id: int,
    decision: str,
    reason: str | None,
    admin_user_id: int,
    pin: str,
) -> FinancialTransaction:
    """ADMIN approves (executes) or rejects a loan disbursement."""
    transaction = get_disbursement(db, loan_id=loan_id)
    loan = get_loan(db, loan_id, company_id=company_id)
    if transaction is None:
        raise exceptions.NotFound(detail="Disbursement not found")
    if transaction.status != TransactionStatus.PENDING:
        raise exceptions.BusinessRuleError(detail="Only pending disbursements can be reviewed")

    if decision == TransactionStatus.REJECTED.value:
        transaction.status = TransactionStatus.REJECTED
        transaction.approved_by = admin_user_id
        transaction.approved_at = datetime.now(UTC)
        transaction.reason = reason or "Disbursement rejected"
        audit_service.log_action(
            db,
            user_id=admin_user_id,
            action="disbursement_rejected",
            table_name="financial_transaction",
            record_id=transaction.transaction_id,
            description=f"Disbursement rejected for loan {loan.loan_number}",
        )
        db.flush()
        return transaction

    if decision != TransactionStatus.APPROVED.value:
        raise exceptions.BusinessRuleError(detail="Unsupported disbursement decision")

    pin_service.verify_pin(db, _get_user(db, admin_user_id), pin)

    account = _lock_bank_account(db, transaction.bank_account_id)
    amount = Decimal(str(transaction.amount))
    if amount > Decimal(str(account.current_balance)):
        transaction.status = TransactionStatus.FAILED
        transaction.reason = "Insufficient bank account balance"
        db.flush()
        raise exceptions.Conflict(detail="Insufficient bank account balance")

    transaction.status = TransactionStatus.APPROVED
    transaction.approved_by = admin_user_id
    transaction.approved_at = datetime.now(UTC)
    db.flush()

    balance_before = Decimal(str(account.current_balance))
    db.add(
        BankTransaction(
            bank_account_id=transaction.bank_account_id,
            financial_transaction_id=transaction.transaction_id,
            transaction_type=TransactionType.LOAN_DISBURSEMENT.value,
            direction=Direction.DEBIT,
            amount=amount,
            balance_before=balance_before,
            balance_after=balance_before - amount,
            transaction_reference=transaction.transaction_reference,
            transaction_date=datetime.now(UTC),
            description=f"Loan disbursement {loan.loan_number}",
        )
    )
    db.flush()

    transaction.status = TransactionStatus.COMPLETED
    transaction.completed_at = datetime.now(UTC)

    start_date = date.today()
    loan.status = LoanStatus.ACTIVE
    loan.start_date = start_date
    loan.maturity_date = _add_months(start_date, _term_months(loan))
    db.add(
        LoanStatusHistory(
            loan_id=loan.loan_id,
            old_status=LoanStatus.APPROVED.value,
            new_status=LoanStatus.ACTIVE.value,
            changed_by=admin_user_id,
            reason="Disbursement approved",
        )
    )
    db.flush()
    schedule_service.generate_schedule(db, loan=loan, start_date=start_date)
    audit_service.log_action(
        db,
        user_id=admin_user_id,
        action="disbursement_approved",
        table_name="financial_transaction",
        record_id=transaction.transaction_id,
        description=f"Disbursement completed for loan {loan.loan_number}",
    )
    return transaction
