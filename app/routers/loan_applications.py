"""Loan application, collateral and decision endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core import exceptions
from app.db.database import get_db
from app.dependencies.auth import get_current_member, get_current_user, require_role
from app.models.auth import UserAccount
from app.models.company import Member
from app.models.loan import (
    CollateralCreate,
    CollateralRead,
    CollateralStatusUpdate,
    LoanApplicationCreate,
    LoanApplicationRead,
    LoanApplicationReview,
    LoanApprovalCreate,
    LoanApprovalRead,
)
from app.models.pagination import Page
from app.services import loan_service, member_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["LoanApplications"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[UserAccount, Depends(get_current_user)]
CurrentMember = Annotated[Member, Depends(get_current_member)]
StaffUser = Annotated[UserAccount, Depends(require_role("FINANCE", "ADMIN"))]


def _is_member(user: UserAccount) -> bool:
    return user.role is not None and user.role.role_name == "MEMBER"


def _scoped_application(db: Session, application_id: int, user: UserAccount):
    application = loan_service.get_application(
        db, application_id, company_id=user.company_id
    )
    if _is_member(user):
        member = member_service.get_member_for_user(
            db, user.user_id, company_id=user.company_id
        )
        if application.member_id != member.member_id:
            raise exceptions.NotFound(detail="Loan application not found")
    return application


@router.post(
    "/loan-applications",
    response_model=LoanApplicationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_loan_application(data: LoanApplicationCreate, db: DbSession, member: CurrentMember):
    """Member submits a loan application with at least one collateral item."""
    application = loan_service.create_application(
        db,
        user_id=member.user_id,
        member=member,
        requested_amount=data.requested_amount,
        purpose=data.purpose,
        collateral_items=data.collateral_items,
    )
    return to_read(application, LoanApplicationRead)


@router.get("/loan-applications", response_model=Page[LoanApplicationRead])
def list_loan_applications(
    db: DbSession,
    user: CurrentUser,
    status_filter: str | None = None,
    member_id: int | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List loan applications of the caller (member own / company staff)."""
    if _is_member(user):
        member = member_service.get_member_for_user(
            db, user.user_id, company_id=user.company_id
        )
        applications = loan_service.list_applications_for_member(
            db,
            member_id=member.member_id,
            company_id=member.company_id,
            status=status_filter,
        )
    else:
        applications = loan_service.list_applications(
            db,
            company_id=user.company_id,
            status=status_filter,
            member_id=member_id,
        )
    return paginate(
        [to_read(application, LoanApplicationRead) for application in applications],
        limit=limit,
        offset=offset,
    )


@router.get("/loan-applications/{application_id}", response_model=LoanApplicationRead)
def get_loan_application(application_id: int, db: DbSession, user: CurrentUser):
    """Fetch a loan application of the caller's company."""
    application = _scoped_application(db, application_id, user)
    return to_read(application, LoanApplicationRead)


@router.post("/loan-applications/{application_id}/cancel", response_model=LoanApplicationRead)
def cancel_loan_application(application_id: int, db: DbSession, user: CurrentUser):
    """Cancel a loan application while it is PENDING or UNDER_REVIEW."""
    _scoped_application(db, application_id, user)
    application = loan_service.cancel_application(
        db,
        application_id=application_id,
        user_id=user.user_id,
        company_id=user.company_id,
    )
    return to_read(application, LoanApplicationRead)


@router.post(
    "/loan-applications/{application_id}/collaterals",
    response_model=CollateralRead,
    status_code=status.HTTP_201_CREATED,
)
def add_collateral(
    application_id: int,
    data: CollateralCreate,
    db: DbSession,
    user: CurrentUser,
):
    """Attach a collateral item while the application is PENDING."""
    _scoped_application(db, application_id, user)
    collateral = loan_service.add_collateral(
        db,
        application_id=application_id,
        company_id=user.company_id,
        collateral_type_id=data.collateral_type_id,
        description=data.description,
        estimated_value=data.estimated_value,
        ownership_document=data.ownership_document,
        condition_desc=data.condition_desc,
    )
    return to_read(collateral, CollateralRead)


@router.patch(
    "/loan-applications/{application_id}/start-review", response_model=LoanApplicationRead
)
def start_review(
    application_id: int,
    data: LoanApplicationReview,
    db: DbSession,
    user: StaffUser,
):
    """Move a loan application into UNDER_REVIEW (FINANCE)."""
    if (data.status.value if hasattr(data.status, "value") else data.status) != "UNDER_REVIEW":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start-review requires status UNDER_REVIEW",
        )
    application = loan_service.start_review(
        db,
        application_id=application_id,
        user_id=user.user_id,
        company_id=user.company_id,
    )
    return to_read(application, LoanApplicationRead)


@router.patch("/collateral/{collateral_id}/status", response_model=CollateralRead)
def update_collateral_status(
    collateral_id: int,
    data: CollateralStatusUpdate,
    db: DbSession,
    user: StaffUser,
):
    """Verify or reject a collateral item (FINANCE)."""
    collateral = loan_service.update_collateral_status(
        db,
        collateral_id=collateral_id,
        status=data.status,
        reason=data.reason,
        user_id=user.user_id,
        company_id=user.company_id,
    )
    return to_read(collateral, CollateralRead)


@router.post(
    "/loan-applications/{application_id}/decision", response_model=LoanApprovalRead
)
def decide_loan_application(
    application_id: int,
    data: LoanApprovalCreate,
    db: DbSession,
    user: StaffUser,
):
    """FINANCE approves (creates the loan) or rejects a loan application."""
    approval = loan_service.decide(
        db,
        application_id=application_id,
        company_id=user.company_id,
        decision=data.decision,
        approved_amount=data.approved_amount,
        reason=data.reason,
        approver_user_id=user.user_id,
        loan_term=data.loan_term,
        term_unit=data.term_unit,
    )
    return to_read(approval, LoanApprovalRead)
