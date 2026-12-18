"""Broadcast messaging: create, list, update, send and read messages."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.auth import UserAccount
from app.models.broadcast import BroadcastMessage, BroadcastRecipient
from app.models.company import Member


def list_broadcasts(db: Session, *, company_id: int) -> list[BroadcastMessage]:
    """List broadcasts of a company."""
    return (
        db.query(BroadcastMessage)
        .filter(BroadcastMessage.company_id == company_id)
        .order_by(BroadcastMessage.broadcast_id.desc())
        .all()
    )


def get_broadcast(db: Session, broadcast_id: int, *, company_id: int) -> BroadcastMessage:
    """Fetch a broadcast of a company or raise a 404."""
    broadcast = db.get(BroadcastMessage, broadcast_id)
    if broadcast is None or broadcast.company_id != company_id:
        raise exceptions.NotFound(detail="Broadcast message not found")
    return broadcast


def create_broadcast(
    db: Session,
    *,
    user: UserAccount,
    company_id: int,
    title: str,
    message: str,
    scheduled_at,
    recipient_user_ids: list[int],
) -> BroadcastMessage:
    """Create a broadcast message for the members of a company."""
    broadcast = BroadcastMessage(
        company_id=company_id,
        created_by=user.user_id,
        title=title,
        message=message,
        scheduled_at=scheduled_at,
    )
    db.add(broadcast)
    db.flush()
    if recipient_user_ids:
        for recipient_user_id in recipient_user_ids:
            db.add(
                BroadcastRecipient(
                    broadcast_id=broadcast.broadcast_id,
                    user_id=recipient_user_id,
                    delivery_status="PENDING",
                )
            )
    else:
        member_rows = (
            db.query(Member)
            .filter(Member.company_id == company_id, Member.status == "ACTIVE")
            .all()
        )
        for member_row in member_rows:
            db.add(
                BroadcastRecipient(
                    broadcast_id=broadcast.broadcast_id,
                    user_id=member_row.user_id,
                    delivery_status="PENDING",
                )
            )
    return broadcast


def update_broadcast(
    db: Session,
    *,
    broadcast_id: int,
    company_id: int,
    title: str | None,
    message: str | None,
    scheduled_at,
) -> BroadcastMessage:
    """Update a broadcast message."""
    broadcast = get_broadcast(db, broadcast_id, company_id=company_id)
    if title is not None:
        broadcast.title = title
    if message is not None:
        broadcast.message = message
    if scheduled_at is not None:
        broadcast.scheduled_at = scheduled_at
    return broadcast


def send_broadcast(
    db: Session,
    *,
    broadcast_id: int,
    user_id: int,
    company_id: int,
) -> BroadcastMessage:
    """Mark pending recipients of a broadcast as SENT (or keep PENDING)."""
    broadcast = get_broadcast(db, broadcast_id, company_id=company_id)
    now = datetime.now(UTC)
    for recipient in broadcast.recipients:
        if recipient.delivery_status == "PENDING":
            if broadcast.scheduled_at is not None and broadcast.scheduled_at > now:
                continue
            recipient.delivery_status = "SENT"
            recipient.sent_at = now
    return broadcast


def list_my_messages(db: Session, *, user_id: int) -> list[BroadcastMessage]:
    """List broadcasts addressed to the current user."""
    return (
        db.query(BroadcastMessage)
        .join(BroadcastRecipient, BroadcastRecipient.broadcast_id == BroadcastMessage.broadcast_id)
        .filter(BroadcastRecipient.user_id == user_id)
        .order_by(BroadcastMessage.broadcast_id.desc())
        .all()
    )


def mark_read(db: Session, *, user_id: int, broadcast_id: int) -> BroadcastRecipient:
    """Mark a broadcast recipient as read."""
    broadcast = (
        db.query(BroadcastMessage)
        .join(BroadcastRecipient, BroadcastRecipient.broadcast_id == BroadcastMessage.broadcast_id)
        .filter(BroadcastRecipient.user_id == user_id, BroadcastMessage.broadcast_id == broadcast_id)
        .first()
    )
    if broadcast is None:
        raise exceptions.NotFound(detail="Broadcast message not found")
    recipient = (
        db.query(BroadcastRecipient)
        .filter(BroadcastRecipient.broadcast_id == broadcast_id, BroadcastRecipient.user_id == user_id)
        .first()
    )
    if recipient is None:
        raise exceptions.NotFound(detail="Broadcast recipient not found")
    recipient.delivery_status = "READ"
    return recipient
