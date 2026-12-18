"""Company loan rule endpoints (ADMIN)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import require_role
from app.models.company import (
    CompanyLoanRuleRead,
    CompanyLoanRuleUpdate,
)
from app.services import loan_rule_service
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["LoanRules"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/loan-rules", response_model=CompanyLoanRuleRead)
def get_loan_rule(
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN", "FINANCE")),
):
    """Return the loan rule of the caller's company."""
    rule = loan_rule_service.get_rule(db, company_id=user.company_id)
    return to_read(rule, CompanyLoanRuleRead)


@router.put("/loan-rules", response_model=CompanyLoanRuleRead)
def update_loan_rule(
    data: CompanyLoanRuleUpdate,
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """Create or update the loan rule of the caller's company."""
    rule = loan_rule_service.update_rule(
        db,
        company_id=user.company_id,
        set_by_admin=user.user_id,
        interest_rate_pct=data.interest_rate_pct,
        punishment_interest_pct=data.punishment_interest_pct,
        loan_guidelines=data.loan_guidelines,
        payment_bank_account_id=data.payment_bank_account_id,
        min_loan_amount=data.min_loan_amount,
        max_loan_amount=data.max_loan_amount,
    )
    return to_read(rule, CompanyLoanRuleRead)
