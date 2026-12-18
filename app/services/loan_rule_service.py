"""Company loan rules (interest rate, penalties, limits, repayment account)."""

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.company import BankAccount, Company, CompanyLoanRule
from app.services import audit_service


def get_rule(db: Session, *, company_id: int) -> CompanyLoanRule:
    """Return the loan rule of a company or raise a 404."""
    rule = (
        db.query(CompanyLoanRule)
        .filter(CompanyLoanRule.company_id == company_id)
        .first()
    )
    if rule is None:
        raise exceptions.NotFound(detail="Loan rule not found")
    return rule


def list_rules(db: Session) -> list[CompanyLoanRule]:
    """List all loan rules."""
    return db.query(CompanyLoanRule).all()


def _check_bank_account(db: Session, *, company_id: int, bank_account_id: int) -> None:
    """Ensure the repayment bank account belongs to the same company."""
    account = db.get(BankAccount, bank_account_id)
    if account is None or account.company_id != company_id:
        raise exceptions.NotFound(detail="Payment bank account not found")


def create_rule(
    db: Session,
    *,
    company_id: int,
    set_by_admin: int,
    interest_rate_pct,
    punishment_interest_pct,
    loan_guidelines: str,
    payment_bank_account_id: int | None,
    min_loan_amount,
    max_loan_amount,
) -> CompanyLoanRule:
    """Create a loan rule for a company."""
    company = db.get(Company, company_id)
    if company is None:
        raise exceptions.NotFound(detail="Company not found")
    if payment_bank_account_id is not None:
        _check_bank_account(
            db, company_id=company_id, bank_account_id=payment_bank_account_id
        )
    rule = CompanyLoanRule(
        company_id=company_id,
        set_by_admin=set_by_admin,
        interest_rate_pct=interest_rate_pct,
        punishment_interest_pct=punishment_interest_pct,
        loan_guidelines=loan_guidelines,
        payment_bank_account_id=payment_bank_account_id,
        min_loan_amount=min_loan_amount,
        max_loan_amount=max_loan_amount,
    )
    db.add(rule)
    db.flush()
    audit_service.log_action(
        db,
        user_id=set_by_admin,
        action="loan_rule_created",
        table_name="company_loan_rule",
        record_id=rule.rule_id,
        description=f"Loan rule created for company {company_id}",
    )
    return rule


def update_rule(
    db: Session,
    *,
    company_id: int,
    set_by_admin: int,
    interest_rate_pct=None,
    punishment_interest_pct=None,
    loan_guidelines: str | None = None,
    payment_bank_account_id: int | None = None,
    min_loan_amount=None,
    max_loan_amount=None,
) -> CompanyLoanRule:
    """Create or update the loan rule of a company."""
    rule = (
        db.query(CompanyLoanRule)
        .filter(CompanyLoanRule.company_id == company_id)
        .first()
    )
    if rule is None:
        if interest_rate_pct is None or loan_guidelines is None or max_loan_amount is None:
            raise exceptions.BusinessRuleError(
                detail="Loan rule requires interest rate, guidelines and max amount"
            )
        return create_rule(
            db,
            company_id=company_id,
            set_by_admin=set_by_admin,
            interest_rate_pct=interest_rate_pct,
            punishment_interest_pct=punishment_interest_pct or 0,
            loan_guidelines=loan_guidelines,
            payment_bank_account_id=payment_bank_account_id,
            min_loan_amount=min_loan_amount or 0,
            max_loan_amount=max_loan_amount,
        )
    if interest_rate_pct is not None:
        rule.interest_rate_pct = interest_rate_pct
    if punishment_interest_pct is not None:
        rule.punishment_interest_pct = punishment_interest_pct
    if loan_guidelines is not None:
        rule.loan_guidelines = loan_guidelines
    if payment_bank_account_id is not None:
        _check_bank_account(
            db, company_id=company_id, bank_account_id=payment_bank_account_id
        )
        rule.payment_bank_account_id = payment_bank_account_id
    if min_loan_amount is not None:
        rule.min_loan_amount = min_loan_amount
    if max_loan_amount is not None:
        rule.max_loan_amount = max_loan_amount
    rule.set_by_admin = set_by_admin
    audit_service.log_action(
        db,
        user_id=set_by_admin,
        action="loan_rule_updated",
        table_name="company_loan_rule",
        record_id=rule.rule_id,
        description=f"Loan rule updated for company {company_id}",
    )
    return rule
