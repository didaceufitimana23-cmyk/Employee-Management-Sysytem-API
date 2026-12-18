from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, CreatedAtMixin, DeliveryStatus, ORMModel, enum_type


# ====================================================================== MODELS
class BroadcastMessage(CreatedAtMixin, Base):
    __tablename__ = "broadcast_message"

    broadcast_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.company_id", ondelete="CASCADE"), index=True
    )
    created_by: Mapped[int] = mapped_column(
        ForeignKey("user_account.user_id"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    recipients: Mapped[list["BroadcastRecipient"]] = relationship(
        back_populates="broadcast", cascade="all, delete-orphan"
    )


class BroadcastRecipient(Base):
    __tablename__ = "broadcast_recipient"
    __table_args__ = (
        UniqueConstraint("broadcast_id", "user_id", name="uq_broadcast_user"),
    )

    recipient_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    broadcast_id: Mapped[int] = mapped_column(
        ForeignKey("broadcast_message.broadcast_id", ondelete="CASCADE")
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_account.user_id", ondelete="CASCADE"), index=True
    )
    delivery_status: Mapped[DeliveryStatus] = mapped_column(
        enum_type(DeliveryStatus, 20),
        default=DeliveryStatus.PENDING,
        server_default=DeliveryStatus.PENDING.value,
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    broadcast: Mapped[BroadcastMessage] = relationship(back_populates="recipients")


# ===================================================================== SCHEMAS
class BroadcastMessageCreate(BaseModel):
    company_id: int | None = None
    created_by: int | None = None
    title: str = Field(max_length=200)
    message: str
    scheduled_at: datetime | None = None
    recipient_user_ids: list[int] = Field(default_factory=list)


class BroadcastMessageUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    message: str | None = None
    scheduled_at: datetime | None = None


class BroadcastRecipientRead(ORMModel):
    recipient_id: int
    broadcast_id: int
    user_id: int
    delivery_status: DeliveryStatus
    sent_at: datetime | None


class BroadcastRecipientStatusUpdate(BaseModel):
    delivery_status: DeliveryStatus


class BroadcastMessageRead(ORMModel):
    broadcast_id: int
    company_id: int
    created_by: int
    title: str
    message: str
    scheduled_at: datetime | None
    sent_at: datetime | None
    created_at: datetime
    recipients: list[BroadcastRecipientRead] = []
