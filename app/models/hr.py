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
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import (
    AttendanceStatus,
    Base,
    LeaveStatus,
    LeaveType,
    ORMModel,
    PayrollStatus,
    TimestampMixin,
    enum_type,
)


class Attendance(TimestampMixin, Base):
    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("employee_id", "attendance_date", name="uq_attendance_employee_day"),
    )

    attendance_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employee.employee_id", ondelete="CASCADE"), index=True
    )
    attendance_date: Mapped[date] = mapped_column(Date)
    check_in_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_out_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[AttendanceStatus] = mapped_column(
        enum_type(AttendanceStatus, 20),
        default=AttendanceStatus.PRESENT,
        server_default=AttendanceStatus.PRESENT.value,
    )
    notes: Mapped[str | None] = mapped_column(Text)


class LeaveRequest(TimestampMixin, Base):
    __tablename__ = "leave_request"
    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="leave_date_range"),
    )

    leave_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employee.employee_id", ondelete="CASCADE"), index=True
    )
    leave_type: Mapped[LeaveType] = mapped_column(enum_type(LeaveType, 20))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[LeaveStatus] = mapped_column(
        enum_type(LeaveStatus, 20),
        default=LeaveStatus.PENDING,
        server_default=LeaveStatus.PENDING.value,
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.user_id", ondelete="SET NULL"), index=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Payroll(TimestampMixin, Base):
    __tablename__ = "payroll"
    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "period_start",
            "period_end",
            name="uq_payroll_employee_period",
        ),
        CheckConstraint("period_end >= period_start", name="payroll_period_range"),
    )

    payroll_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employee.employee_id", ondelete="CASCADE"), index=True
    )
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    basic_salary: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    allowances: Mapped[Decimal] = mapped_column(
        Numeric(15, 2), default=Decimal("0.00"), server_default="0.00"
    )
    deductions: Mapped[Decimal] = mapped_column(
        Numeric(15, 2), default=Decimal("0.00"), server_default="0.00"
    )
    net_salary: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    status: Mapped[PayrollStatus] = mapped_column(
        enum_type(PayrollStatus, 20),
        default=PayrollStatus.DRAFT,
        server_default=PayrollStatus.DRAFT.value,
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AttendanceCreate(BaseModel):
    employee_id: int
    attendance_date: date
    check_in_time: datetime | None = None
    check_out_time: datetime | None = None
    status: AttendanceStatus = AttendanceStatus.PRESENT
    notes: str | None = None


class AttendanceUpdate(BaseModel):
    check_in_time: datetime | None = None
    check_out_time: datetime | None = None
    status: AttendanceStatus | None = None
    notes: str | None = None


class AttendanceRead(ORMModel):
    attendance_id: int
    employee_id: int
    attendance_date: date
    check_in_time: datetime | None
    check_out_time: datetime | None
    status: AttendanceStatus
    notes: str | None
    created_at: datetime
    updated_at: datetime


class LeaveCreate(BaseModel):
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str = Field(min_length=1)


class LeaveReview(BaseModel):
    status: LeaveStatus


class LeaveRead(ORMModel):
    leave_id: int
    employee_id: int
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str
    status: LeaveStatus
    reviewed_by: int | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PayrollCreate(BaseModel):
    employee_id: int
    period_start: date
    period_end: date
    basic_salary: Decimal = Field(ge=0)
    allowances: Decimal = Field(default=Decimal("0"), ge=0)
    deductions: Decimal = Field(default=Decimal("0"), ge=0)


class PayrollUpdate(BaseModel):
    basic_salary: Decimal | None = Field(default=None, ge=0)
    allowances: Decimal | None = Field(default=None, ge=0)
    deductions: Decimal | None = Field(default=None, ge=0)
    status: PayrollStatus | None = None


class PayrollRead(ORMModel):
    payroll_id: int
    employee_id: int
    period_start: date
    period_end: date
    basic_salary: Decimal
    allowances: Decimal
    deductions: Decimal
    net_salary: Decimal
    status: PayrollStatus
    paid_at: datetime | None
    created_at: datetime
    updated_at: datetime
