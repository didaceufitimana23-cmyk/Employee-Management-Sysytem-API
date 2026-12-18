"""Disbursement endpoints: FINANCE initiates, ADMIN approves / rejects."""


from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import require_role
from app.models.payment import FinancialTransactionRead
from app.services import disbursement_service
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Disbursements"])


class DisbursementInitiatePayload(BaseModel):
    pin: str
    transaction_reference: str | None = None


class DisbursementReviewPayload(BaseModel):
    status: str
    reason: str | None = None
    pin: str


@router.post("/loans/{loan_id}/disbursement", response_model=FinancialTransactionRead)
def initiate_disbursement(
    loan_id: int,
    data: DisbursementInitiatePayload,
    db: Session = Depends(get_db),
    user=Depends(require_role("FINANCE")),
):
    """FINANCE initiates a loan disbursement (requires the transaction PIN)."""
    transaction = disbursement_service.initiate_disbursement(
        db,
        loan_id=loan_id,
        user_id=user.user_id,
        company_id=user.company_id,
        finance_user_id=user.user_id,
        pin=data.pin,
        transaction_reference=data.transaction_reference,
    )
    return to_read(transaction, FinancialTransactionRead)


@router.patch("/disbursements/{loan_id}/review", response_model=FinancialTransactionRead)
def review_disbursement(
    loan_id: int,
    data: DisbursementReviewPayload,
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """ADMIN approves (executes) or rejects a loan disbursement."""
    transaction = disbursement_service.review_disbursement(
        db,
        loan_id=loan_id,
        company_id=user.company_id,
        decision=data.status,
        reason=data.reason,
        admin_user_id=user.user_id,
        pin=data.pin,
    )
    return to_read(transaction, FinancialTransactionRead)
