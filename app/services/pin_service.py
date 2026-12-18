"""Transaction PIN handling: set / verify with lockout after repeated failures."""

from datetime import UTC, datetime, timedelta

import bcrypt
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.auth import TransactionPin, UserAccount

PIN_MAX_ATTEMPTS = 5
PIN_LOCK_MINUTES = 15


def hash_pin(pin: str) -> str:
    """Hash a numeric PIN with bcrypt."""
    return bcrypt.hashpw(pin.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def get_pin(db: Session, user: UserAccount) -> TransactionPin | None:
    """Return the transaction PIN row of a user (or None when not set)."""
    return db.query(TransactionPin).filter(TransactionPin.user_id == user.user_id).first()


def _persist_failure(
    db: Session, *, pin_id: int, failed_attempts: int, locked_until: datetime | None
) -> None:
    """Persist a failed attempt in its own transaction.

    The request transaction is rolled back when the PIN exception propagates,
    so the lockout counter must be written independently to survive.
    """
    bind = db.get_bind()
    engine = getattr(bind, "engine", bind)
    with Session(bind=engine) as failure_db:
        failure_db.execute(
            update(TransactionPin)
            .where(TransactionPin.pin_id == pin_id)
            .values(failed_attempts=failed_attempts, locked_until=locked_until)
        )
        failure_db.commit()


def set_pin(db: Session, user: UserAccount, pin: str) -> TransactionPin:
    """Create or update the PIN of a user and reset the failure counter."""
    existing = get_pin(db, user)
    pin_hash = hash_pin(pin)
    if existing is None:
        pin_row = TransactionPin(
            user_id=user.user_id,
            pin_hash=pin_hash,
            failed_attempts=0,
            locked_until=None,
        )
        db.add(pin_row)
        db.flush()
        return pin_row
    existing.pin_hash = pin_hash
    existing.failed_attempts = 0
    existing.locked_until = None
    return existing


def verify_pin(db: Session, user: UserAccount, pin: str) -> TransactionPin:
    """Verify a transaction PIN; locks the account after too many failures."""
    pin_row = get_pin(db, user)
    now = datetime.now(UTC)
    if pin_row is None or (
        pin_row.locked_until is not None and pin_row.locked_until > now
    ):
        raise exceptions.InvalidPin(detail="Transaction PIN is locked")

    if pin_row.pin_hash is None or not bcrypt.checkpw(
        pin.encode("utf-8"), pin_row.pin_hash.encode("utf-8")
    ):
        attempts = (pin_row.failed_attempts or 0) + 1
        locked_until = None
        if attempts >= PIN_MAX_ATTEMPTS:
            locked_until = now + timedelta(minutes=PIN_LOCK_MINUTES)
        _persist_failure(
            db,
            pin_id=pin_row.pin_id,
            failed_attempts=attempts,
            locked_until=locked_until,
        )
        db.expire(pin_row)
        if locked_until is not None:
            raise exceptions.InvalidPin(detail="Too many failed attempts")
        raise exceptions.InvalidPin(detail="Invalid transaction PIN")

    pin_row.failed_attempts = 0
    pin_row.locked_until = None
    return pin_row


def require_valid_pin(db: Session, user: UserAccount, pin: str) -> TransactionPin:
    """Validate the transaction PIN of a user (used for money movements)."""
    return verify_pin(db, user, pin)
