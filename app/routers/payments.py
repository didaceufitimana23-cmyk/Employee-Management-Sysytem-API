"""Payment (repayment proof) endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import get_current_member, get_current_user, require_role
from app.models.auth import UserAccount
from app.models.company import Member
from app.models.pagination import Page
from app.models.payment import PaymentCreate, PaymentRead, PaymentReview
from app.services import member_service, payment_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Payments"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[UserAccount, Depends(get_current_user)]
CurrentMember = Annotated[Member, Depends(get_current_member)]


def _is_member(user: UserAccount) -> bool:
    return user.role is not None and user.role.role_name == "MEMBER"


@router.post("/payments", response_model=PaymentRead, status_code=status.HTTP_201_CREATED)
def create_payment(data: PaymentCreate, db: DbSession, member: CurrentMember):
    """Member submits a repayment payment proof."""
    payment = payment_service.create_payment(
        db,
        user_id=member.user_id,
        member_id=member.member_id,
        loan_id=data.loan_id,
        schedule_id=data.schedule_id,
        payment_method_id=data.payment_method_id,
        amount=data.amount,
        proof_document=data.proof_document,
        transaction_reference=data.transaction_reference,
    )
    return to_read(payment, PaymentRead)


@router.get("/payments", response_model=Page[PaymentRead])
def list_payments(
    db: DbSession,
    user: CurrentUser,
    status_filter: str | None = None,
    loan_id: int | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List payments (member own / company staff)."""
    if _is_member(user):
        member = member_service.get_member_for_user(
            db, user.user_id, company_id=user.company_id
        )
        payments = payment_service.list_payments(
            db,
            company_id=member.company_id,
            status=status_filter,
            member_id=member.member_id,
            loan_id=loan_id,
        )
    else:
        payments = payment_service.list_payments(
            db,
            company_id=user.company_id,
            status=status_filter,
            loan_id=loan_id,
        )
    return paginate(
        [to_read(payment, PaymentRead) for payment in payments],
        limit=limit,
        offset=offset,
    )


@router.get("/payments/{payment_id}", response_model=PaymentRead)
def get_payment(payment_id: int, db: DbSession, user: CurrentUser):
    """Fetch a payment of the caller's company (members only their own)."""
    payment = payment_service.get_payment(db, payment_id, company_id=user.company_id)
    if _is_member(user):
        member = member_service.get_member_for_user(
            db, user.user_id, company_id=user.company_id
        )
        if payment.member_id != member.member_id:
            from app.core import exceptions

            raise exceptions.NotFound(detail="Payment not found")
    return to_read(payment, PaymentRead)


@router.patch("/payments/{payment_id}/review", response_model=PaymentRead)
def review_payment(
    payment_id: int,
    data: PaymentReview,
    db: DbSession,
    user: Annotated[UserAccount, Depends(require_role("FINANCE"))],
):
    """FINANCE approves (with PIN) or rejects a payment proof."""
    payment = payment_service.review_payment(
        db,
        payment_id=payment_id,
        company_id=user.company_id,
        reviewer_user_id=user.user_id,
        decision_status=data.status.value if hasattr(data.status, "value") else data.status,
        rejection_reason=data.rejection_reason,
        pin=data.pin,
    )
    return to_read(payment, PaymentRead)


@router.post("/payments/{payment_id}/cancel", response_model=PaymentRead)
def cancel_payment(payment_id: int, db: DbSession, user: CurrentUser):
    """Member cancels their own payment while it is PENDING."""
    payment = payment_service.cancel_payment(
        db,
        payment_id=payment_id,
        user_id=user.user_id,
        company_id=user.company_id,
    )
    return to_read(payment, PaymentRead)
