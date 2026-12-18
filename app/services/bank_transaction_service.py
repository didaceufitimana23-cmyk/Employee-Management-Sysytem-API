"""Bank / financial transaction ledger queries (read only, scoped by company)."""

from datetime import UTC, date, datetime, time

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.company import BankAccount
from app.models.loan import Loan
from app.models.payment import BankTransaction, FinancialTransaction


def list_bank_transactions(
    db: Session,
    *,
    company_id: int,
    bank_account_id: int | None = None,
    transaction_type: str | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[BankTransaction]:
    """List bank transactions of a company with optional filters."""
    query = (
        db.query(BankTransaction)
        .join(BankAccount, BankAccount.bank_account_id == BankTransaction.bank_account_id)
        .filter(BankAccount.company_id == company_id)
    )
    if bank_account_id is not None:
        query = query.filter(BankTransaction.bank_account_id == bank_account_id)
    if transaction_type is not None:
        query = query.filter(BankTransaction.transaction_type == transaction_type)
    if status is not None:
        query = query.join(
            FinancialTransaction,
            FinancialTransaction.transaction_id == BankTransaction.financial_transaction_id,
        ).filter(FinancialTransaction.status == status)
    if date_from is not None:
        query = query.filter(
            BankTransaction.transaction_date
            >= datetime.combine(date_from, time.min, tzinfo=UTC)
        )
    if date_to is not None:
        query = query.filter(
            BankTransaction.transaction_date
            <= datetime.combine(date_to, time.max, tzinfo=UTC)
        )
    return query.order_by(BankTransaction.transaction_date.desc()).all()


def get_bank_transaction(
    db: Session, bank_transaction_id: int, *, company_id: int
) -> BankTransaction:
    """Fetch a bank transaction of a company or raise a 404."""
    bank_transaction = db.get(BankTransaction, bank_transaction_id)
    if bank_transaction is None:
        raise exceptions.NotFound(detail="Bank transaction not found")
    bank_account = db.get(BankAccount, bank_transaction.bank_account_id)
    if bank_account is None or bank_account.company_id != company_id:
        raise exceptions.NotFound(detail="Bank transaction not found")
    return bank_transaction


def list_financial_transactions(
    db: Session,
    *,
    company_id: int,
    status: str | None = None,
    transaction_type: str | None = None,
    loan_id: int | None = None,
) -> list[FinancialTransaction]:
    """List financial transactions of a company with optional filters."""
    query = (
        db.query(FinancialTransaction)
        .join(Loan, Loan.loan_id == FinancialTransaction.loan_id)
        .filter(Loan.company_id == company_id)
    )
    if status is not None:
        query = query.filter(FinancialTransaction.status == status)
    if transaction_type is not None:
        query = query.filter(FinancialTransaction.transaction_type == transaction_type)
    if loan_id is not None:
        query = query.filter(FinancialTransaction.loan_id == loan_id)
    return query.order_by(FinancialTransaction.initiated_at.desc()).all()


def get_financial_transaction(
    db: Session, transaction_id: int, *, company_id: int
) -> FinancialTransaction:
    """Fetch a financial transaction of a company or raise a 404."""
    transaction = db.get(FinancialTransaction, transaction_id)
    if transaction is None or transaction.loan is None or transaction.loan.company_id != company_id:
        raise exceptions.NotFound(detail="Financial transaction not found")
    return transaction
