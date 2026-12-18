"""Payment method service (user level, single default)."""

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.payment import PaymentMethod


def list_payment_methods(db: Session, *, user_id: int) -> list[PaymentMethod]:
    """List payment methods of a user."""
    return db.query(PaymentMethod).filter(PaymentMethod.user_id == user_id).all()


def get_payment_method(db: Session, payment_method_id: int, *, user_id: int) -> PaymentMethod:
    """Fetch a payment method of a user or raise a 404."""
    method = db.get(PaymentMethod, payment_method_id)
    if method is None or method.user_id != user_id:
        raise exceptions.NotFound(detail="Payment method not found")
    return method


def create_payment_method(
    db: Session,
    *,
    user_id: int,
    method_type,
    account_reference: str,
    is_default: bool,
) -> PaymentMethod:
    """Create a payment method."""
    if is_default:
        db.query(PaymentMethod).filter(PaymentMethod.user_id == user_id).update({"is_default": False})
    method = PaymentMethod(
        user_id=user_id,
        method_type=method_type,
        account_reference=account_reference,
        is_default=is_default,
    )
    db.add(method)
    db.flush()
    return method


def update_payment_method(
    db: Session,
    *,
    payment_method_id: int,
    user_id: int,
    account_reference: str | None,
    is_default: bool | None,
) -> PaymentMethod:
    """Update a payment method."""
    method = get_payment_method(db, payment_method_id, user_id=user_id)
    if account_reference is not None:
        method.account_reference = account_reference
    if is_default is not None:
        method.is_default = is_default
        if is_default:
            db.query(PaymentMethod).filter(PaymentMethod.user_id == user_id).update({"is_default": False})
    return method
