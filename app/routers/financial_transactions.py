"""Financial transaction endpoints (read only, scoped by company, finance/admin)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import require_role
from app.models.pagination import Page
from app.models.payment import FinancialTransactionRead
from app.services import bank_transaction_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["FinancialTransactions"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/financial-transactions", response_model=Page[FinancialTransactionRead])
def list_financial_transactions(
    db: Session = Depends(get_db),
    user=Depends(require_role("FINANCE", "ADMIN")),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List financial transactions of the caller's company."""
    transactions = bank_transaction_service.list_financial_transactions(db, company_id=user.company_id)
    return paginate(
        [to_read(transaction, FinancialTransactionRead) for transaction in transactions],
        limit=limit,
        offset=offset,
    )


@router.get("/financial-transactions/{transaction_id}", response_model=FinancialTransactionRead)
def get_financial_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("FINANCE", "ADMIN")),
):
    """Fetch a single financial transaction."""
    transaction = bank_transaction_service.get_financial_transaction(
        db,
        transaction_id,
        company_id=user.company_id,
    )
    return to_read(transaction, FinancialTransactionRead)
