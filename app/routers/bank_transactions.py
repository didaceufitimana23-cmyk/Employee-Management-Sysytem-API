"""Bank transaction ledger endpoints (read only, scoped by company)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import require_role
from app.models.pagination import Page
from app.models.payment import BankTransactionRead
from app.services import bank_transaction_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["BankTransactions"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/bank-transactions", response_model=Page[BankTransactionRead])
def list_bank_transactions(
    db: Session = Depends(get_db),
    user=Depends(require_role("FINANCE", "ADMIN")),
    bank_account_id: int | None = None,
    transaction_type: str | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List the bank ledger of the caller's company."""
    transactions = bank_transaction_service.list_bank_transactions(
        db,
        company_id=user.company_id,
        bank_account_id=bank_account_id,
        transaction_type=transaction_type,
        status=status,
        date_from=date_from,
        date_to=date_to,
    )
    return paginate(
        [to_read(transaction, BankTransactionRead) for transaction in transactions],
        limit=limit,
        offset=offset,
    )


@router.get("/bank-transactions/{bank_transaction_id}", response_model=BankTransactionRead)
def get_bank_transaction(
    bank_transaction_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("FINANCE", "ADMIN")),
):
    """Fetch a single bank transaction."""
    transaction = bank_transaction_service.get_bank_transaction(
        db,
        bank_transaction_id,
        company_id=user.company_id,
    )
    return to_read(transaction, BankTransactionRead)
