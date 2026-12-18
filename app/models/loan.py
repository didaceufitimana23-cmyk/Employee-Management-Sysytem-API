from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import (
    ApplicationStatus,
    Base,
    CollateralStatus,
    CreatedAtMixin,
    Decision,
    LoanStatus,
    ORMModel,
    PenaltyStatus,
    RiskLevel,
    ScheduleStatus,
    TermUnit,
    TimestampMixin,
    enum_type,
)


# ====================================================================== MODELS
class CollateralType(Base):
    __tablename__ = "collateral_type"

    collateral_type_id: Mapped[int] = mapped_column(
        SmallInteger, Identity(), primary_key=True
    )
    type_name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text)


class LoanApplication(TimestampMixin, Base):
    __tablename__ = "loan_application"
    __table_args__ = (
        CheckConstraint("requested_amount > 0", name="requested_amount_pos"),
    )

    application_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.company_id", ondelete="CASCADE"), index=True
    )
    member_id: Mapped[int] = mapped_column(ForeignKey("member.member_id"), index=True)
    requested_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    purpose: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ApplicationStatus] = mapped_column(
        enum_type(ApplicationStatus),
        default=ApplicationStatus.PENDING,
        server_default=ApplicationStatus.PENDING.value,
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.user_id", ondelete="SET NULL"), index=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(Text)

    collateral_items: Mapped[list["Collateral"]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )


class Collateral(Base):
    __tablename__ = "collateral"
    __table_args__ = (
        CheckConstraint("estimated_value > 0", name="estimated_value_pos"),
    )

    collateral_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("loan_application.application_id", ondelete="CASCADE"), index=True
    )
    collateral_type_id: Mapped[int] = mapped_column(
        ForeignKey("collateral_type.collateral_type_id"), index=True
    )
    description: Mapped[str] = mapped_column(Text)
    estimated_value: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    ownership_document: Mapped[str] = mapped_column(Text)
    condition_desc: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[CollateralStatus] = mapped_column(
        enum_type(CollateralStatus),
        default=CollateralStatus.PENDING,
        server_default=CollateralStatus.PENDING.value,
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    application: Mapped[LoanApplication] = relationship(back_populates="collateral_items")
    collateral_type: Mapped[CollateralType] = relationship()


class LoanApproval(Base):
    __tablename__ = "loan_approval"

    approval_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("loan_application.application_id", ondelete="CASCADE"), unique=True
    )
    approved_by: Mapped[int] = mapped_column(
        ForeignKey("user_account.user_id"), index=True
    )
    decision: Mapped[Decision] = mapped_column(enum_type(Decision, 20))
    approved_amount: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    reason: Mapped[str | None] = mapped_column(Text)
    decision_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Loan(TimestampMixin, Base):
    __tablename__ = "loan"
    __table_args__ = (
        CheckConstraint("principal_amount > 0", name="principal_pos"),
        CheckConstraint("applied_interest_rate >= 0", name="interest_nonneg"),
        CheckConstraint("loan_term > 0", name="term_pos"),
        CheckConstraint("total_repayable >= principal_amount", name="total_repayable"),
    )

    loan_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.company_id"), index=True
    )
    application_id: Mapped[int] = mapped_column(
        ForeignKey("loan_application.application_id"), unique=True
    )
    member_id: Mapped[int] = mapped_column(ForeignKey("member.member_id"), index=True)
    loan_number: Mapped[str] = mapped_column(String(50), unique=True)
    principal_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    applied_interest_rate: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    total_repayable: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    loan_term: Mapped[int] = mapped_column(Integer)
    term_unit: Mapped[TermUnit] = mapped_column(
        enum_type(TermUnit, 20),
        default=TermUnit.MONTH,
        server_default=TermUnit.MONTH.value,
    )
    start_date: Mapped[date | None] = mapped_column(Date)
    maturity_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[LoanStatus] = mapped_column(
        enum_type(LoanStatus),
        default=LoanStatus.APPROVED,
        server_default=LoanStatus.APPROVED.value,
    )

    schedule: Mapped[list["RepaymentSchedule"]] = relationship(
        back_populates="loan",
        cascade="all, delete-orphan",
        order_by="RepaymentSchedule.installment_number",
    )
    penalties: Mapped[list["Penalty"]] = relationship(
        back_populates="loan", cascade="all, delete-orphan"
    )
    status_history: Mapped[list["LoanStatusHistory"]] = relationship(
        back_populates="loan", cascade="all, delete-orphan"
    )


class LoanStatusHistory(Base):
    __tablename__ = "loan_status_history"

    history_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    loan_id: Mapped[int] = mapped_column(
        ForeignKey("loan.loan_id", ondelete="CASCADE"), index=True
    )
    old_status: Mapped[str | None] = mapped_column(String(30))
    new_status: Mapped[str] = mapped_column(String(30))
    changed_by: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.user_id", ondelete="SET NULL"), index=True
    )
    reason: Mapped[str | None] = mapped_column(Text)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    loan: Mapped[Loan] = relationship(back_populates="status_history")


class RepaymentSchedule(CreatedAtMixin, Base):
    __tablename__ = "repayment_schedule"
    __table_args__ = (
        UniqueConstraint("loan_id", "installment_number", name="uq_schedule_installment"),
        CheckConstraint("installment_number > 0", name="installment_pos"),
        CheckConstraint("principal_due >= 0", name="principal_due_nonneg"),
        CheckConstraint("interest_due >= 0", name="interest_due_nonneg"),
        CheckConstraint("total_due >= 0", name="total_due_nonneg"),
        CheckConstraint("amount_paid >= 0", name="amount_paid_nonneg"),
        CheckConstraint("remaining_amount >= 0", name="remaining_nonneg"),
    )

    schedule_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    loan_id: Mapped[int] = mapped_column(
        ForeignKey("loan.loan_id", ondelete="CASCADE")
    )
    installment_number: Mapped[int] = mapped_column(Integer)
    due_date: Mapped[date] = mapped_column(Date)
    principal_due: Mapped[Decimal] = mapped_column(
        Numeric(15, 2), default=Decimal("0.00"), server_default="0.00"
    )
    interest_due: Mapped[Decimal] = mapped_column(
        Numeric(15, 2), default=Decimal("0.00"), server_default="0.00"
    )
    total_due: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    amount_paid: Mapped[Decimal] = mapped_column(
        Numeric(15, 2), default=Decimal("0.00"), server_default="0.00"
    )
    remaining_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    status: Mapped[ScheduleStatus] = mapped_column(
        enum_type(ScheduleStatus, 20),
        default=ScheduleStatus.PENDING,
        server_default=ScheduleStatus.PENDING.value,
    )

    loan: Mapped[Loan] = relationship(back_populates="schedule")


class Penalty(CreatedAtMixin, Base):
    __tablename__ = "penalty"
    __table_args__ = (CheckConstraint("amount >= 0", name="amount_nonneg"),)

    penalty_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    loan_id: Mapped[int] = mapped_column(
        ForeignKey("loan.loan_id", ondelete="CASCADE"), index=True
    )
    schedule_id: Mapped[int | None] = mapped_column(
        ForeignKey("repayment_schedule.schedule_id", ondelete="SET NULL"), index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    reason: Mapped[str | None] = mapped_column(Text)
    applied_date: Mapped[date] = mapped_column(Date)
    status: Mapped[PenaltyStatus] = mapped_column(
        enum_type(PenaltyStatus, 20),
        default=PenaltyStatus.UNPAID,
        server_default=PenaltyStatus.UNPAID.value,
    )

    loan: Mapped[Loan] = relationship(back_populates="penalties")


# ===================================================================== SCHEMAS
# ---- Collateral type
class CollateralTypeCreate(BaseModel):
    type_name: str = Field(max_length=100)
    description: str | None = None


class CollateralTypeUpdate(BaseModel):
    type_name: str | None = Field(default=None, max_length=100)
    description: str | None = None


class CollateralTypeRead(ORMModel):
    collateral_type_id: int
    type_name: str
    description: str | None


# ---- Collateral
class CollateralCreate(BaseModel):
    collateral_type_id: int
    description: str
    estimated_value: Decimal = Field(gt=0)
    ownership_document: str  # file path / URL
    condition_desc: str | None = Field(default=None, max_length=100)


class CollateralStatusUpdate(BaseModel):
    status: CollateralStatus
    reason: str | None = None


class CollateralRead(ORMModel):
    collateral_id: int
    application_id: int
    collateral_type_id: int
    description: str
    estimated_value: Decimal
    ownership_document: str
    condition_desc: str | None
    status: CollateralStatus
    submitted_at: datetime


# ---- Loan application
class LoanApplicationCreate(BaseModel):
    company_id: int | None = None  # resolved from the authenticated member
    member_id: int | None = None  # resolved from the authenticated member
    requested_amount: Decimal = Field(gt=0)
    purpose: str | None = None
    collateral_items: list[CollateralCreate] = Field(default_factory=list)


class LoanApplicationReview(BaseModel):
    status: ApplicationStatus
    rejection_reason: str | None = None


class LoanApplicationRead(ORMModel):
    application_id: int
    company_id: int
    member_id: int
    requested_amount: Decimal
    purpose: str | None
    status: ApplicationStatus
    reviewed_by: int | None
    reviewed_at: datetime | None
    rejection_reason: str | None
    created_at: datetime
    updated_at: datetime
    credit_score: int | None = None
    risk_level: RiskLevel | None = None
    collateral_items: list[CollateralRead] = []


# ---- Loan approval
class LoanApprovalCreate(BaseModel):
    application_id: int | None = None  # taken from the path when omitted
    approved_by: int | None = None  # taken from the authenticated user when omitted
    decision: Decision
    approved_amount: Decimal | None = Field(default=None, gt=0)
    reason: str | None = None
    loan_term: int | None = Field(default=None, gt=0)
    term_unit: TermUnit = TermUnit.MONTH


class LoanApprovalRead(ORMModel):
    approval_id: int
    application_id: int
    approved_by: int
    decision: Decision
    approved_amount: Decimal | None
    reason: str | None
    decision_date: datetime


# ---- Repayment schedule
class RepaymentScheduleCreate(BaseModel):
    installment_number: int = Field(gt=0)
    due_date: date
    principal_due: Decimal = Field(default=Decimal(0), ge=0)
    interest_due: Decimal = Field(default=Decimal(0), ge=0)
    total_due: Decimal = Field(ge=0)


class RepaymentScheduleRead(ORMModel):
    schedule_id: int
    loan_id: int
    installment_number: int
    due_date: date
    principal_due: Decimal
    interest_due: Decimal
    total_due: Decimal
    amount_paid: Decimal
    remaining_amount: Decimal
    status: ScheduleStatus
    created_at: datetime


# ---- Penalty
class PenaltyCreate(BaseModel):
    loan_id: int
    schedule_id: int | None = None
    amount: Decimal = Field(ge=0)
    reason: str | None = None
    applied_date: date


class PenaltyStatusUpdate(BaseModel):
    status: PenaltyStatus
    reason: str | None = None


class PenaltyRead(ORMModel):
    penalty_id: int
    loan_id: int
    schedule_id: int | None
    amount: Decimal
    reason: str | None
    applied_date: date
    status: PenaltyStatus
    created_at: datetime


# ---- Loan status history
class LoanStatusHistoryRead(ORMModel):
    history_id: int
    loan_id: int
    old_status: str | None
    new_status: str
    changed_by: int | None
    reason: str | None
    changed_at: datetime


# ---- Loan
class LoanCreate(BaseModel):
    company_id: int
    application_id: int
    member_id: int
    loan_number: str = Field(max_length=50)
    principal_amount: Decimal = Field(gt=0)
    applied_interest_rate: Decimal = Field(ge=0)
    total_repayable: Decimal = Field(gt=0)
    loan_term: int = Field(gt=0)
    term_unit: TermUnit = TermUnit.MONTH
    start_date: date | None = None
    maturity_date: date | None = None


class LoanStatusUpdate(BaseModel):
    status: LoanStatus
    reason: str | None = None


class LoanRead(ORMModel):
    loan_id: int
    company_id: int
    application_id: int
    member_id: int
    loan_number: str
    principal_amount: Decimal
    applied_interest_rate: Decimal
    total_repayable: Decimal
    loan_term: int
    term_unit: TermUnit
    start_date: date | None
    maturity_date: date | None
    status: LoanStatus
    created_at: datetime
    updated_at: datetime


class LoanDetailRead(LoanRead):
    schedule: list[RepaymentScheduleRead] = []
    penalties: list[PenaltyRead] = []


class LoanSummaryRead(LoanRead):
    outstanding_principal: Decimal
    outstanding_interest: Decimal
    outstanding_penalties: Decimal
    outstanding_amount: Decimal
    amount_paid: Decimal
    next_due_date: date | None
