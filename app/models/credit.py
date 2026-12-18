from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, ORMModel, RiskLevel, TimestampMixin, enum_type


# ====================================================================== MODELS
class CreditScore(TimestampMixin, Base):
    __tablename__ = "credit_score"
    __table_args__ = (CheckConstraint("score BETWEEN 0 AND 1000", name="score_range"),)

    credit_score_id: Mapped[int] = mapped_column(
        BigInteger, Identity(), primary_key=True
    )
    member_id: Mapped[int] = mapped_column(
        ForeignKey("member.member_id", ondelete="CASCADE"), unique=True
    )
    score: Mapped[int] = mapped_column(Integer)
    risk_level: Mapped[RiskLevel] = mapped_column(enum_type(RiskLevel, 20))
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class CreditScoreHistory(Base):
    __tablename__ = "credit_score_history"
    __table_args__ = (CheckConstraint("score BETWEEN 0 AND 1000", name="score_range"),)

    history_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    member_id: Mapped[int] = mapped_column(
        ForeignKey("member.member_id", ondelete="CASCADE"), index=True
    )
    loan_id: Mapped[int | None] = mapped_column(
        ForeignKey("loan.loan_id", ondelete="SET NULL"), index=True
    )
    previous_score: Mapped[int | None] = mapped_column(Integer)
    score: Mapped[int] = mapped_column(Integer)
    score_change: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(Text)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# ===================================================================== SCHEMAS
class CreditScoreCreate(BaseModel):
    member_id: int
    score: int = Field(ge=0, le=1000)
    risk_level: RiskLevel


class CreditScoreUpdate(BaseModel):
    score: int = Field(ge=0, le=1000)
    risk_level: RiskLevel
    loan_id: int | None = None
    reason: str | None = None


class CreditScoreRead(ORMModel):
    credit_score_id: int
    member_id: int
    score: int
    risk_level: RiskLevel
    calculated_at: datetime
    created_at: datetime
    updated_at: datetime


class CreditScoreHistoryCreate(BaseModel):
    member_id: int
    loan_id: int | None = None
    previous_score: int | None = Field(default=None, ge=0, le=1000)
    score: int = Field(ge=0, le=1000)
    score_change: int | None = None
    reason: str | None = None


class CreditScoreHistoryRead(ORMModel):
    history_id: int
    member_id: int
    loan_id: int | None
    previous_score: int | None
    score: int
    score_change: int | None
    reason: str | None
    calculated_at: datetime
