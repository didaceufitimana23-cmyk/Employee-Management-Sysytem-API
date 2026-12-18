"""Loan application, collateral verification and loan approval services."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core import exceptions
from app.core.config import settings
from app.core.constants import risk_is_at_least
from app.models.base import (
    ApplicationStatus,
    CollateralStatus,
    Decision,
    LoanStatus,
    TermUnit,
)
from app.models.company import Company, CompanyLoanRule, Member
from app.models.loan import (
    Collateral,
    CollateralType,
    Loan,
    LoanApplication,
    LoanApproval,
    LoanStatusHistory,
)
from app.services import audit_service, credit_score_service, reference_service

ZERO = Decimal("0.00")
TWO_PLACES = Decimal("0.01")


def _dec(value) -> Decimal:
    """Convert a possibly Decimal/float/int DB value to Decimal."""
    return Decimal(str(value)) if value is not None else Decimal(0)


def _status_value(status) -> str:
    return str(status.value if hasattr(status, "value") else status)


def get_application(db: Session, application_id: int, *, company_id: int) -> LoanApplication:
    """Fetch a loan application of a company or raise a 404."""
    application = db.get(LoanApplication, application_id)
    if application is None or application.company_id != company_id:
        raise exceptions.NotFound(detail="Loan application not found")
    return application


def get_loan(db: Session, loan_id: int, *, company_id: int) -> Loan:
    """Fetch a loan of a company or raise a 404."""
    loan = db.get(Loan, loan_id)
    if loan is None or loan.company_id != company_id:
        raise exceptions.NotFound(detail="Loan not found")
    return loan


def list_loans(
    db: Session,
    *,
    company_id: int,
    member_id: int | None = None,
    status: str | None = None,
) -> list[Loan]:
    """List loans of a company, optionally filtered."""
    query = db.query(Loan).filter(Loan.company_id == company_id)
    if member_id is not None:
        query = query.filter(Loan.member_id == member_id)
    if status is not None:
        query = query.filter(Loan.status == status)
    return query.order_by(Loan.loan_id.desc()).all()


def get_loan_summary(db: Session, loan: Loan) -> dict:
    """Compute the outstanding / paid amounts and the next due date of a loan."""
    from app.models.loan import Penalty, RepaymentSchedule

    schedules = (
        db.query(RepaymentSchedule)
        .filter(RepaymentSchedule.loan_id == loan.loan_id)
        .order_by(RepaymentSchedule.installment_number)
        .all()
    )
    outstanding_principal = ZERO
    outstanding_interest = ZERO
    amount_paid = ZERO
    next_due_date = None
    for schedule in schedules:
        amount_paid += _dec(schedule.amount_paid)
        if _status_value(schedule.status) == "PAID":
            continue
        outstanding_principal += _dec(schedule.remaining_amount) - _dec(schedule.interest_due)
        outstanding_interest += _dec(schedule.interest_due)
        if next_due_date is None:
            next_due_date = schedule.due_date
    outstanding_principal = max(outstanding_principal, ZERO)
    outstanding_penalties = sum(
        (
            _dec(penalty.amount)
            for penalty in db.query(Penalty).filter(
                Penalty.loan_id == loan.loan_id,
                Penalty.status == "UNPAID",
            )
        ),
        ZERO,
    )
    outstanding_amount = outstanding_principal + outstanding_interest + outstanding_penalties
    return {
        "loan_id": loan.loan_id,
        "company_id": loan.company_id,
        "application_id": loan.application_id,
        "member_id": loan.member_id,
        "loan_number": loan.loan_number,
        "principal_amount": _dec(loan.principal_amount),
        "applied_interest_rate": _dec(loan.applied_interest_rate),
        "total_repayable": _dec(loan.total_repayable),
        "loan_term": loan.loan_term,
        "term_unit": loan.term_unit,
        "start_date": loan.start_date,
        "maturity_date": loan.maturity_date,
        "status": loan.status,
        "created_at": loan.created_at,
        "updated_at": loan.updated_at,
        "outstanding_principal": outstanding_principal,
        "outstanding_interest": outstanding_interest,
        "outstanding_penalties": outstanding_penalties,
        "outstanding_amount": outstanding_amount,
        "amount_paid": amount_paid,
        "next_due_date": next_due_date,
    }


def _open_application_exists(db: Session, *, member_id: int) -> bool:
    open_statuses = (
        ApplicationStatus.PENDING,
        ApplicationStatus.UNDER_REVIEW,
        ApplicationStatus.APPROVED,
    )
    for status in open_statuses:
        if (
            db.query(LoanApplication)
            .filter(
                LoanApplication.member_id == member_id,
                LoanApplication.status == status,
            )
            .first()
            is not None
        ):
            return True
    active_loan_statuses = (
        LoanStatus.APPROVED,
        LoanStatus.ACTIVE,
        LoanStatus.PARTIALLY_PAID,
        LoanStatus.OVERDUE,
        LoanStatus.DEFAULTED,
    )
    for status in active_loan_statuses:
        if (
            db.query(Loan)
            .filter(Loan.member_id == member_id, Loan.status == status)
            .first()
            is not None
        ):
            return True
    return False


def _require_verified_collateral(db: Session, application: LoanApplication) -> Collateral:
    """Business rule: an approval needs at least one VERIFIED collateral."""
    verified = [
        item
        for item in application.collateral_items
        if item.status == CollateralStatus.VERIFIED
    ]
    if not verified:
        raise exceptions.BusinessRuleError(detail="At least one verified collateral is required")
    return verified[0]


def create_application(
    db: Session,
    *,
    user_id: int,
    member: Member,
    requested_amount: Decimal,
    purpose: str | None,
    collateral_items: list,
) -> LoanApplication:
    """Member submits a loan application with at least one collateral item."""
    company = db.get(Company, member.company_id)
    if company is None:
        raise exceptions.NotFound(detail="Company not found")
    if _status_value(company.status) != "ACTIVE":
        raise exceptions.Forbidden(detail="Company is not active")
    if _status_value(member.status) != "ACTIVE":
        raise exceptions.BusinessRuleError(detail="Only active members may apply for loans")

    if settings.NEW_LOAN_REJECTION_ENABLED:
        score = credit_score_service.get_score(db, member.member_id)
        if risk_is_at_least(
            _status_value(score.risk_level), settings.NEW_LOAN_MAX_RISK_LEVEL
        ):
            raise exceptions.BusinessRuleError(
                detail="Member risk level is too high for a new loan"
            )

    rule = (
        db.query(CompanyLoanRule)
        .filter(CompanyLoanRule.company_id == member.company_id)
        .first()
    )
    if rule is None:
        raise exceptions.BusinessRuleError(detail="Company loan rule is not configured")
    if rule.payment_bank_account_id is None:
        raise exceptions.BusinessRuleError(
            detail="Company loan rule has no payment bank account configured"
        )
    if requested_amount < rule.min_loan_amount or requested_amount > rule.max_loan_amount:
        raise exceptions.BusinessRuleError(detail="Requested amount is outside the loan rule limits")
    if not collateral_items:
        raise exceptions.BusinessRuleError(detail="At least one collateral is required")
    if _open_application_exists(db, member_id=member.member_id):
        raise exceptions.Conflict(detail="Member already has an open loan application")

    application = LoanApplication(
        company_id=member.company_id,
        member_id=member.member_id,
        requested_amount=requested_amount,
        purpose=purpose,
        status=ApplicationStatus.PENDING,
    )
    db.add(application)
    db.flush()

    for item in collateral_items:
        collateral = Collateral(
            application_id=application.application_id,
            collateral_type_id=item.collateral_type_id,
            description=item.description,
            estimated_value=item.estimated_value,
            ownership_document=item.ownership_document,
            condition_desc=item.condition_desc,
            status=CollateralStatus.PENDING,
        )
        db.add(collateral)
        db.flush()

    audit_service.log_action(
        db,
        user_id=user_id,
        action="loan_application_created",
        table_name="loan_application",
        record_id=application.application_id,
        description=f"Loan application {application.application_id} created",
    )
    return application


def list_applications(
    db: Session,
    *,
    company_id: int,
    status: str | None = None,
    member_id: int | None = None,
) -> list[LoanApplication]:
    """List loan applications of a company, optionally filtered."""
    query = db.query(LoanApplication).filter(LoanApplication.company_id == company_id)
    if status is not None:
        query = query.filter(LoanApplication.status == status)
    if member_id is not None:
        query = query.filter(LoanApplication.member_id == member_id)
    return query.order_by(LoanApplication.created_at.desc()).all()


def get_application_for_member(
    db: Session, *, member_id: int, company_id: int
) -> LoanApplication | None:
    """Return the open (or latest) application of a member."""
    return (
        db.query(LoanApplication)
        .filter(
            LoanApplication.member_id == member_id,
            LoanApplication.company_id == company_id,
        )
        .order_by(LoanApplication.created_at.desc())
        .first()
    )


def list_applications_for_member(
    db: Session,
    *,
    member_id: int,
    company_id: int,
    status: str | None = None,
) -> list[LoanApplication]:
    """List all applications of a member inside a company."""
    query = db.query(LoanApplication).filter(
        LoanApplication.member_id == member_id,
        LoanApplication.company_id == company_id,
    )
    if status is not None:
        query = query.filter(LoanApplication.status == status)
    return query.order_by(LoanApplication.created_at.desc()).all()


def cancel_application(
    db: Session,
    *,
    application_id: int,
    user_id: int,
    company_id: int,
) -> LoanApplication:
    """Cancel a loan application that is still PENDING or UNDER_REVIEW."""
    application = get_application(db, application_id, company_id=company_id)
    current = _status_value(application.status)
    if current not in {ApplicationStatus.PENDING.value, ApplicationStatus.UNDER_REVIEW.value}:
        raise exceptions.BusinessRuleError(detail="Only pending applications can be cancelled")
    application.status = ApplicationStatus.CANCELLED
    audit_service.log_action(
        db,
        user_id=user_id,
        action="loan_application_cancelled",
        table_name="loan_application",
        record_id=application_id,
        description=f"Loan application {application_id} cancelled",
    )
    return application


def add_collateral(
    db: Session,
    *,
    application_id: int,
    company_id: int,
    collateral_type_id: int,
    description: str,
    estimated_value: Decimal,
    ownership_document: str,
    condition_desc: str | None,
) -> Collateral:
    """Attach an additional collateral item while the application is PENDING."""
    application = get_application(db, application_id, company_id=company_id)
    if _status_value(application.status) != ApplicationStatus.PENDING.value:
        raise exceptions.BusinessRuleError(detail="Collateral can only be added to pending applications")
    collateral_type = db.get(CollateralType, collateral_type_id)
    if collateral_type is None:
        raise exceptions.NotFound(detail="Collateral type not found")
    collateral = Collateral(
        application_id=application_id,
        collateral_type_id=collateral_type_id,
        description=description,
        estimated_value=estimated_value,
        ownership_document=ownership_document,
        condition_desc=condition_desc,
        status=CollateralStatus.PENDING,
    )
    db.add(collateral)
    db.flush()
    return collateral


def start_review(
    db: Session,
    *,
    application_id: int,
    user_id: int,
    company_id: int,
) -> LoanApplication:
    """Move a loan application into UNDER_REVIEW."""
    application = get_application(db, application_id, company_id=company_id)
    if _status_value(application.status) != ApplicationStatus.PENDING.value:
        raise exceptions.BusinessRuleError(detail="Only pending applications can be reviewed")
    application.status = ApplicationStatus.UNDER_REVIEW
    application.reviewed_by = user_id
    application.reviewed_at = datetime.now(UTC)
    audit_service.log_action(
        db,
        user_id=user_id,
        action="loan_application_started_review",
        table_name="loan_application",
        record_id=application_id,
        description=f"Loan application {application_id} started review",
    )
    return application


def update_collateral_status(
    db: Session,
    *,
    collateral_id: int,
    status: CollateralStatus,
    reason: str | None,
    user_id: int,
    company_id: int,
) -> Collateral:
    """Verify or reject a collateral item."""
    collateral = db.get(Collateral, collateral_id)
    if collateral is None or collateral.application.company_id != company_id:
        raise exceptions.NotFound(detail="Collateral not found")
    collateral.status = status
    if status == CollateralStatus.REJECTED and not reason:
        raise exceptions.BusinessRuleError(detail="Rejection reason is required")
    audit_service.log_action(
        db,
        user_id=user_id,
        action="collateral_status_updated",
        table_name="collateral",
        record_id=collateral_id,
        description=f"Collateral {collateral_id} status -> {status.value}",
    )
    return collateral


def decide(
    db: Session,
    *,
    application_id: int,
    company_id: int,
    decision: Decision,
    approved_amount: Decimal | None,
    reason: str | None,
    approver_user_id: int,
    loan_term: int | None,
    term_unit: TermUnit,
) -> LoanApproval:
    """Make the FINANCE decision: approve (creates the loan) or reject."""
    application = get_application(db, application_id, company_id=company_id)
    if _status_value(application.status) not in {
        ApplicationStatus.PENDING.value,
        ApplicationStatus.UNDER_REVIEW.value,
    }:
        raise exceptions.Conflict(detail="Loan application has already been decided")
    if db.query(LoanApproval).filter(LoanApproval.application_id == application_id).first() is not None:
        raise exceptions.Conflict(detail="Loan application has already been decided")

    approval = LoanApproval(
        application_id=application.application_id,
        approved_by=approver_user_id,
        decision=decision,
        approved_amount=approved_amount,
        reason=reason,
        decision_date=datetime.now(UTC),
    )
    db.add(approval)
    db.flush()

    if decision == Decision.APPROVED:
        _require_verified_collateral(db, application)
        if approved_amount is None:
            raise exceptions.BusinessRuleError(detail="approved_amount is required for an approval")
        if approved_amount > application.requested_amount:
            raise exceptions.BusinessRuleError(detail="approved_amount cannot exceed the requested amount")
        rule = (
            db.query(CompanyLoanRule)
            .filter(CompanyLoanRule.company_id == company_id)
            .first()
        )
        if rule is None:
            raise exceptions.NotFound(detail="Company loan rule not found")
        if approved_amount < rule.min_loan_amount or approved_amount > rule.max_loan_amount:
            raise exceptions.BusinessRuleError(detail="approved_amount is outside the loan rule limits")
        if loan_term is None or loan_term <= 0:
            raise exceptions.BusinessRuleError(detail="loan_term is required at approval")

        application.status = ApplicationStatus.APPROVED
        application.reviewed_by = approver_user_id
        application.reviewed_at = datetime.now(UTC)
        application.rejection_reason = None
        for item in application.collateral_items:
            item.status = CollateralStatus.HELD

        total_repayable = (
            approved_amount
            * (Decimal(1) + _dec(rule.interest_rate_pct) / Decimal(100))
        ).quantize(Decimal("0.01"))
        loan = Loan(
            company_id=company_id,
            application_id=application.application_id,
            member_id=application.member_id,
            loan_number=reference_service.generate_loan_number(db),
            principal_amount=approved_amount,
            applied_interest_rate=_dec(rule.interest_rate_pct),
            total_repayable=total_repayable,
            loan_term=loan_term,
            term_unit=term_unit,
            status=LoanStatus.APPROVED,
        )
        db.add(loan)
        db.flush()
        loan.status_history.append(
            LoanStatusHistory(
                loan_id=loan.loan_id,
                old_status=None,
                new_status=LoanStatus.APPROVED,
                changed_by=approver_user_id,
                reason="Loan approved",
            )
        )

        audit_service.log_action(
            db,
            user_id=approver_user_id,
            action="loan_approved",
            table_name="loan",
            record_id=loan.loan_id,
            description=f"Loan {loan.loan_number} approved",
        )
    else:
        if not reason:
            raise exceptions.BusinessRuleError(detail="Rejection reason is required")
        application.status = ApplicationStatus.REJECTED
        application.rejection_reason = reason
        for item in application.collateral_items:
            item.status = CollateralStatus.RELEASED
        audit_service.log_action(
            db,
            user_id=approver_user_id,
            action="loan_rejected",
            table_name="loan_application",
            record_id=application.application_id,
            description=f"Loan application {application.application_id} rejected",
        )

    db.flush()
    return approval
