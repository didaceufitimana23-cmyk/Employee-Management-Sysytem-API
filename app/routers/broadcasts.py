"""Broadcast message endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.auth import UserAccount
from app.models.broadcast import (
    BroadcastMessageCreate,
    BroadcastMessageRead,
    BroadcastMessageUpdate,
    BroadcastRecipientRead,
)
from app.models.pagination import Page
from app.services import broadcast_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Broadcasts"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[UserAccount, Depends(get_current_user)]
StaffUser = Annotated[UserAccount, Depends(require_role("ADMIN", "FINANCE"))]


@router.get("/broadcasts/me/messages", response_model=Page[BroadcastMessageRead])
def list_my_messages(
    db: DbSession,
    user: CurrentUser,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List broadcasts addressed to the current user."""
    messages = broadcast_service.list_my_messages(db, user_id=user.user_id)
    return paginate(
        [to_read(message, BroadcastMessageRead) for message in messages],
        limit=limit,
        offset=offset,
    )


@router.patch("/broadcasts/me/messages/{broadcast_id}/read", response_model=BroadcastRecipientRead)
def mark_message_read(broadcast_id: int, db: DbSession, user: CurrentUser):
    """Mark a broadcast message as read by the current user."""
    recipient = broadcast_service.mark_read(db, user_id=user.user_id, broadcast_id=broadcast_id)
    return to_read(recipient, BroadcastRecipientRead)


@router.post("/broadcasts", response_model=BroadcastMessageRead, status_code=status.HTTP_201_CREATED)
def create_broadcast(data: BroadcastMessageCreate, db: DbSession, user: StaffUser):
    """Create a broadcast message for the members of a company."""
    broadcast = broadcast_service.create_broadcast(
        db,
        user=user,
        company_id=user.company_id,
        title=data.title,
        message=data.message,
        scheduled_at=data.scheduled_at,
        recipient_user_ids=data.recipient_user_ids,
    )
    return to_read(broadcast, BroadcastMessageRead)


@router.get("/broadcasts", response_model=Page[BroadcastMessageRead])
def list_broadcasts(
    db: DbSession,
    user: StaffUser,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List broadcasts of the caller's company."""
    broadcasts = broadcast_service.list_broadcasts(db, company_id=user.company_id)
    return paginate(
        [to_read(broadcast, BroadcastMessageRead) for broadcast in broadcasts],
        limit=limit,
        offset=offset,
    )


@router.get("/broadcasts/{broadcast_id}", response_model=BroadcastMessageRead)
def get_broadcast(broadcast_id: int, db: DbSession, user: StaffUser):
    """Fetch a broadcast of the caller's company."""
    broadcast = broadcast_service.get_broadcast(db, broadcast_id, company_id=user.company_id)
    return to_read(broadcast, BroadcastMessageRead)


@router.patch("/broadcasts/{broadcast_id}", response_model=BroadcastMessageRead)
def update_broadcast(
    broadcast_id: int, data: BroadcastMessageUpdate, db: DbSession, user: StaffUser
):
    """Update a broadcast message."""
    broadcast = broadcast_service.update_broadcast(
        db,
        broadcast_id=broadcast_id,
        company_id=user.company_id,
        title=data.title,
        message=data.message,
        scheduled_at=data.scheduled_at,
    )
    return to_read(broadcast, BroadcastMessageRead)


@router.post("/broadcasts/{broadcast_id}/send", response_model=BroadcastMessageRead)
def send_broadcast(broadcast_id: int, db: DbSession, user: StaffUser):
    """Send a broadcast message (marks pending recipients SENT)."""
    broadcast = broadcast_service.send_broadcast(
        db,
        broadcast_id=broadcast_id,
        user_id=user.user_id,
        company_id=user.company_id,
    )
    return to_read(broadcast, BroadcastMessageRead)
