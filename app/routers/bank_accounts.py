"""Bank account endpoints (balance is read-only, changes happen via bank transactions)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import require_role
from app.models.company import (
    BankAccountCreate,
    BankAccountRead,
    BankAccountUpdate,
)
from app.models.pagination import Page
from app.services import bank_account_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["BankAccounts"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/bank-accounts", response_model=Page[BankAccountRead])
def list_bank_accounts(
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN", "FINANCE")),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List bank accounts of the caller's company."""
    accounts = bank_account_service.list_bank_accounts(db, company_id=user.company_id)
    return paginate(
        [to_read(account, BankAccountRead) for account in accounts],
        limit=limit,
        offset=offset,
    )


@router.post("/bank-accounts", response_model=BankAccountRead, status_code=status.HTTP_201_CREATED)
def create_bank_account(
    data: BankAccountCreate,
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """Create a bank account for the company (opening balance defaults to 0)."""
    account = bank_account_service.create_bank_account(
        db,
        company_id=user.company_id,
        bank_name=data.bank_name,
        account_name=data.account_name,
        account_number=data.account_number,
        currency=data.currency,
    )
    return to_read(account, BankAccountRead)


@router.get("/bank-accounts/{bank_account_id}", response_model=BankAccountRead)
def get_bank_account(
    bank_account_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN", "FINANCE")),
):
    """Fetch a bank account of the caller's company."""
    account = bank_account_service.get_bank_account(db, bank_account_id, company_id=user.company_id)
    return to_read(account, BankAccountRead)


@router.patch("/bank-accounts/{bank_account_id}", response_model=BankAccountRead)
def update_bank_account(
    bank_account_id: int,
    data: BankAccountUpdate,
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """Update a bank account (balance is read-only here)."""
    account = bank_account_service.update_bank_account(
        db,
        bank_account_id,
        company_id=user.company_id,
        account_name=data.account_name,
        status=data.status,
    )
    return to_read(account, BankAccountRead)
