"""Bank account management (balance is read-only, changes happen via bank transactions)."""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.base import BankAccountStatus
from app.models.company import BankAccount, Company


def list_bank_accounts(db: Session, *, company_id: int) -> list[BankAccount]:
    """List bank accounts of a company."""
    return (
        db.query(BankAccount)
        .filter(BankAccount.company_id == company_id)
        .order_by(BankAccount.bank_account_id)
        .all()
    )


def get_bank_account(db: Session, bank_account_id: int, *, company_id: int) -> BankAccount:
    """Fetch a bank account of a company or raise a 404."""
    account = db.get(BankAccount, bank_account_id)
    if account is None or account.company_id != company_id:
        raise exceptions.NotFound(detail="Bank account not found")
    return account


def create_bank_account(
    db: Session,
    *,
    company_id: int,
    bank_name: str,
    account_name: str,
    account_number: str,
    currency: str = "RWF",
) -> BankAccount:
    """Create a bank account for a company (opening balance defaults to 0)."""
    company = db.get(Company, company_id)
    if company is None:
        raise exceptions.NotFound(detail="Company not found")
    account = BankAccount(
        company_id=company_id,
        bank_name=bank_name,
        account_name=account_name,
        account_number=account_number,
        currency=currency,
        current_balance=Decimal("0.00"),
        status=BankAccountStatus.ACTIVE,
    )
    db.add(account)
    db.flush()
    return account


def update_bank_account(
    db: Session,
    bank_account_id: int,
    *,
    company_id: int,
    account_name: str | None = None,
    status: str | None = None,
) -> BankAccount:
    """Update a bank account (balance is read-only here)."""
    account = get_bank_account(db, bank_account_id, company_id=company_id)
    if account_name is not None:
        account.account_name = account_name
    if status is not None:
        account.status = status
    return account
