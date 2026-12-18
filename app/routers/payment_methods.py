"""Payment method endpoints (current user manages own methods, single default)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.pagination import Page
from app.models.payment import (
    PaymentMethodCreate,
    PaymentMethodRead,
    PaymentMethodUpdate,
)
from app.services import payment_method_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["PaymentMethods"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/payment-methods", response_model=Page[PaymentMethodRead])
def list_payment_methods(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List payment methods of the current user."""
    methods = payment_method_service.list_payment_methods(db, user_id=user.user_id)
    return paginate(
        [to_read(method, PaymentMethodRead) for method in methods],
        limit=limit,
        offset=offset,
    )


@router.post("/payment-methods", response_model=PaymentMethodRead, status_code=201)
def create_payment_method(
    data: PaymentMethodCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Create a payment method for the current user."""
    method = payment_method_service.create_payment_method(
        db,
        user_id=user.user_id,
        method_type=data.method_type,
        account_reference=data.account_reference,
        is_default=data.is_default,
    )
    return to_read(method, PaymentMethodRead)


@router.patch("/payment-methods/{payment_method_id}", response_model=PaymentMethodRead)
def update_payment_method(
    payment_method_id: int,
    data: PaymentMethodUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Update a payment method (account reference / default flag)."""
    method = payment_method_service.update_payment_method(
        db,
        payment_method_id=payment_method_id,
        user_id=user.user_id,
        account_reference=data.account_reference,
        is_default=data.is_default,
    )
    return to_read(method, PaymentMethodRead)
