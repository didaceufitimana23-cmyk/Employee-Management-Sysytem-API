from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import (
    Base,
    CreatedAtMixin,
    Direction,
    ORMModel,
    PaymentMethodType,
    PaymentStatus,
    TransactionStatus,
    TransactionType,
    enum_type,
)

if TYPE_CHECKING:
    from app.models.loan import Loan


# ====================================================================== MODELS
class PaymentMethod(CreatedAtMixin, Base):
    __tablename__ = "payment_method"

    payment_method_id: Mapped[int] = mapped_column(
        BigInteger, Identity(), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_account.user_id", ondelete="CASCADE"), index=True
    )
    method_type: Mapped[PaymentMethodType] = mapped_column(
        enum_type(PaymentMethodType)
    )
    account_reference: Mapped[str] = mapped_column(Text)
    is_default: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )


class Payment(CreatedAtMixin, Base):
    __tablename__ = "payment"
    __table_args__ = (CheckConstraint("amount > 0", name="amount_pos"),)

    payment_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loan.loan_id"), index=True)
    schedule_id: Mapped[int | None] = mapped_column(
        ForeignKey("repayment_schedule.schedule_id", ondelete="SET NULL"), index=True
    )
    member_id: Mapped[int] = mapped_column(ForeignKey("member.member_id"), index=True)
    payment_method_id: Mapped[int | None] = mapped_column(
        ForeignKey("payment_method.payment_method_id", ondelete="SET NULL"), index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    proof_document: Mapped[str] = mapped_column(Text)
    status: Mapped[PaymentStatus] = mapped_column(
        enum_type(PaymentStatus, 20),
        default=PaymentStatus.PENDING,
        server_default=PaymentStatus.PENDING.value,
    )
    approved_by: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.user_id", ondelete="SET NULL"), index=True
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    payment_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    transaction_reference: Mapped[str | None] = mapped_column(String(100), unique=True)

    loan: Mapped["Loan"] = relationship("Loan")


class FinancialTransaction(Base):
    __tablename__ = "financial_transaction"
    __table_args__ = (CheckConstraint("amount > 0", name="amount_pos"),)

    transaction_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    loan_id: Mapped[int | None] = mapped_column(ForeignKey("loan.loan_id"), index=True)
    bank_account_id: Mapped[int] = mapped_column(
        ForeignKey("bank_account.bank_account_id"), index=True
    )
    initiated_by: Mapped[int] = mapped_column(
        ForeignKey("user_account.user_id"), index=True
    )
    approved_by: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.user_id", ondelete="SET NULL"), index=True
    )
    transaction_type: Mapped[TransactionType] = mapped_column(
        enum_type(TransactionType, 40)
    )
    direction: Mapped[Direction] = mapped_column(enum_type(Direction, 10))
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    transaction_reference: Mapped[str] = mapped_column(String(100), unique=True)
    status: Mapped[TransactionStatus] = mapped_column(
        enum_type(TransactionStatus, 20),
        default=TransactionStatus.PENDING,
        server_default=TransactionStatus.PENDING.value,
    )
    reason: Mapped[str | None] = mapped_column(Text)
    initiated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    loan: Mapped["Loan"] = relationship("Loan")


class BankTransaction(Base):
    """balance_before / balance_after are filled by the DB trigger
    fn_apply_bank_transaction (see the SQL dump), not by the application."""

    __tablename__ = "bank_transaction"
    __table_args__ = (CheckConstraint("amount > 0", name="amount_pos"),)

    bank_transaction_id: Mapped[int] = mapped_column(
        BigInteger, Identity(), primary_key=True
    )
    bank_account_id: Mapped[int] = mapped_column(
        ForeignKey("bank_account.bank_account_id"), index=True
    )
    financial_transaction_id: Mapped[int] = mapped_column(
        ForeignKey("financial_transaction.transaction_id"), unique=True
    )
    transaction_type: Mapped[str] = mapped_column(String(40))
    direction: Mapped[Direction] = mapped_column(enum_type(Direction, 10))
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    balance_before: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    balance_after: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    transaction_reference: Mapped[str] = mapped_column(String(100), unique=True)
    transaction_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    description: Mapped[str | None] = mapped_column(Text)


# ===================================================================== SCHEMAS
# ---- Payment method
class PaymentMethodCreate(BaseModel):
    user_id: int
    method_type: PaymentMethodType
    account_reference: str
    is_default: bool = False


class PaymentMethodUpdate(BaseModel):
    account_reference: str | None = None
    is_default: bool | None = None


class PaymentMethodRead(ORMModel):
    payment_method_id: int
    user_id: int
    method_type: PaymentMethodType
    account_reference: str
    is_default: bool
    created_at: datetime


# ---- Payment
class PaymentCreate(BaseModel):
    loan_id: int
    schedule_id: int | None = None
    member_id: int | None = None  # resolved from the authenticated member
    payment_method_id: int | None = None
    amount: Decimal = Field(gt=0)
    proof_document: str  # file path / URL
    transaction_reference: str | None = Field(default=None, max_length=100)


class PaymentReview(BaseModel):
    """FINANCE approves / rejects a payment proof."""
    status: PaymentStatus
    rejection_reason: str | None = None
    pin: str  # transaction PIN required for approval


class PaymentRead(ORMModel):
    payment_id: int
    loan_id: int
    schedule_id: int | None
    member_id: int
    payment_method_id: int | None
    amount: Decimal
    proof_document: str
    status: PaymentStatus
    approved_by: int | None
    rejection_reason: str | None
    payment_date: datetime
    transaction_reference: str | None
    created_at: datetime


# ---- Financial transaction
class FinancialTransactionCreate(BaseModel):
    loan_id: int | None = None
    bank_account_id: int
    initiated_by: int  # must be a FINANCE user (enforced by DB trigger)
    transaction_type: TransactionType
    direction: Direction
    amount: Decimal = Field(gt=0)
    transaction_reference: str = Field(max_length=100)
    reason: str | None = None


class FinancialTransactionReview(BaseModel):
    status: TransactionStatus
    approved_by: int | None = None
    reason: str | None = None


class FinancialTransactionRead(ORMModel):
    transaction_id: int
    loan_id: int | None
    bank_account_id: int
    initiated_by: int
    approved_by: int | None
    transaction_type: TransactionType
    direction: Direction
    amount: Decimal
    transaction_reference: str
    status: TransactionStatus
    reason: str | None
    initiated_at: datetime
    approved_at: datetime | None
    completed_at: datetime | None


# ---- Bank transaction
class BankTransactionCreate(BaseModel):
    bank_account_id: int
    financial_transaction_id: int
    transaction_type: str = Field(max_length=40)
    direction: Direction
    amount: Decimal = Field(gt=0)
    transaction_reference: str = Field(max_length=100)
    description: str | None = None


class BankTransactionRead(ORMModel):
    bank_transaction_id: int
    bank_account_id: int
    financial_transaction_id: int
    transaction_type: str
    direction: Direction
    amount: Decimal
    balance_before: Decimal
    balance_after: Decimal
    transaction_reference: str
    transaction_date: datetime
    description: str | None
