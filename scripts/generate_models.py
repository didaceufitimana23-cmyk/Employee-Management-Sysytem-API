"""
Generates the SQLAlchemy 2.0 models + Pydantic v2 schemas for money_lending_db.

Usage (run from your project root):
    python script.py                    # writes into ./models
    python script.py --dir app/models   # writes into ./app/models
    python script.py --force            # overwrite files that already exist

Requires: sqlalchemy>=2.0, pydantic>=2, pydantic[email] (email-validator)
"""

import argparse
from pathlib import Path

FILES: dict[str, str] = {}

# =====================================================================
FILES["__init__.py"] = r"""from . import auth, broadcast, company, credit, loan, payment
from .auth import AuditLog, Role, TransactionPin, UserAccount
from .base import Base
from .broadcast import BroadcastMessage, BroadcastRecipient
from .company import (
    BankAccount, Company, CompanyLoanRule, Department, Employee, Member,
)
from .credit import CreditScore, CreditScoreHistory
from .loan import (
    Collateral, CollateralType, Loan, LoanApplication, LoanApproval,
    LoanStatusHistory, Penalty, RepaymentSchedule,
)
from .payment import BankTransaction, FinancialTransaction, Payment, PaymentMethod

__all__ = [
    "Base",
    "Role", "UserAccount", "TransactionPin", "AuditLog",
    "Company", "Department", "Employee", "Member", "BankAccount", "CompanyLoanRule",
    "CollateralType", "LoanApplication", "Collateral", "LoanApproval", "Loan",
    "LoanStatusHistory", "RepaymentSchedule", "Penalty",
    "PaymentMethod", "Payment", "FinancialTransaction", "BankTransaction",
    "CreditScore", "CreditScoreHistory",
    "BroadcastMessage", "BroadcastRecipient",
]
"""

# =====================================================================
FILES["base.py"] = r'''from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict
from sqlalchemy import DateTime, Enum as SAEnum, MetaData, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class ORMModel(BaseModel):
    """Base class for all *Read schemas (reads from SQLAlchemy objects)."""
    model_config = ConfigDict(from_attributes=True)


def enum_type(cls: type[Enum], length: int = 30) -> SAEnum:
    """Stored as VARCHAR + CHECK constraint, like the original SQL."""
    return SAEnum(
        cls,
        name=cls.__name__.lower(),
        native_enum=False,
        length=length,
        create_constraint=True,
        values_callable=lambda e: [m.value for m in e],
    )


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TimestampMixin(CreatedAtMixin):
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


# ------------------------------------------------------------------ Enums
class RoleName(str, Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    ADMIN = "ADMIN"
    FINANCE = "FINANCE"
    MEMBER = "MEMBER"


class CompanyStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"


class EntityStatus(str, Enum):  # employee, member
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"


class UserStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    LOCKED = "LOCKED"


class BankAccountStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    BLOCKED = "BLOCKED"


class ApplicationStatus(str, Enum):
    PENDING = "PENDING"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class CollateralStatus(str, Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    HELD = "HELD"
    RELEASED = "RELEASED"


class Decision(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class TermUnit(str, Enum):
    DAY = "DAY"
    WEEK = "WEEK"
    MONTH = "MONTH"
    YEAR = "YEAR"


class LoanStatus(str, Enum):
    APPROVED = "APPROVED"
    ACTIVE = "ACTIVE"
    PARTIALLY_PAID = "PARTIALLY_PAID"
    OVERDUE = "OVERDUE"
    DEFAULTED = "DEFAULTED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class ScheduleStatus(str, Enum):
    PENDING = "PENDING"
    PARTIAL = "PARTIAL"
    PAID = "PAID"
    OVERDUE = "OVERDUE"


class PaymentMethodType(str, Enum):
    BANK_ACCOUNT = "BANK_ACCOUNT"
    MOBILE_MONEY = "MOBILE_MONEY"
    SALARY_DEDUCTION = "SALARY_DEDUCTION"
    CASH = "CASH"


class PaymentStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class PenaltyStatus(str, Enum):
    UNPAID = "UNPAID"
    PAID = "PAID"
    WAIVED = "WAIVED"


class TransactionType(str, Enum):
    LOAN_DISBURSEMENT = "LOAN_DISBURSEMENT"
    LOAN_REPAYMENT = "LOAN_REPAYMENT"
    PENALTY_PAYMENT = "PENALTY_PAYMENT"
    REFUND = "REFUND"


class Direction(str, Enum):
    DEBIT = "DEBIT"
    CREDIT = "CREDIT"


class TransactionStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class RiskLevel(str, Enum):
    VERY_LOW = "VERY_LOW"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    VERY_HIGH = "VERY_HIGH"


class DeliveryStatus(str, Enum):
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"
    READ = "READ"
'''

# =====================================================================
FILES["auth.py"] = r"""from datetime import datetime

from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import (
    BigInteger, DateTime, ForeignKey, Identity, Integer, SmallInteger, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import (
    Base, CreatedAtMixin, ORMModel, TimestampMixin, UserStatus, enum_type,
)


# ====================================================================== MODELS
class Role(Base):
    __tablename__ = "role"

    role_id: Mapped[int] = mapped_column(SmallInteger, Identity(), primary_key=True)
    role_name: Mapped[str] = mapped_column(String(30), unique=True)
    description: Mapped[str | None] = mapped_column(Text)

    users: Mapped[list["UserAccount"]] = relationship(back_populates="role")


class UserAccount(TimestampMixin, Base):
    __tablename__ = "user_account"

    user_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    company_id: Mapped[int | None] = mapped_column(
        ForeignKey("company.company_id", ondelete="CASCADE"), index=True
    )
    employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employee.employee_id", ondelete="SET NULL"), unique=True
    )
    role_id: Mapped[int] = mapped_column(ForeignKey("role.role_id"), index=True)
    national_id: Mapped[str] = mapped_column(String(50), unique=True)
    username: Mapped[str] = mapped_column(String(100), unique=True)
    email: Mapped[str] = mapped_column(String(150), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    status: Mapped[UserStatus] = mapped_column(
        enum_type(UserStatus),
        default=UserStatus.ACTIVE,
        server_default=UserStatus.ACTIVE.value,
    )
    status_managed_by: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.user_id", ondelete="SET NULL"), index=True
    )
    last_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    role: Mapped[Role] = relationship(back_populates="users")


class TransactionPin(TimestampMixin, Base):
    __tablename__ = "transaction_pin"

    pin_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_account.user_id", ondelete="CASCADE"), unique=True
    )
    pin_hash: Mapped[str] = mapped_column(Text)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(CreatedAtMixin, Base):
    __tablename__ = "audit_log"

    audit_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_account.user_id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(String(100))
    table_name: Mapped[str | None] = mapped_column(String(100))
    record_id: Mapped[int | None] = mapped_column(BigInteger)
    description: Mapped[str | None] = mapped_column(Text)
    ip_address: Mapped[str | None] = mapped_column(String(45))


# ===================================================================== SCHEMAS
# ---- Role
class RoleCreate(BaseModel):
    role_name: str = Field(max_length=30)
    description: str | None = None


class RoleUpdate(BaseModel):
    role_name: str | None = Field(default=None, max_length=30)
    description: str | None = None


class RoleRead(ORMModel):
    role_id: int
    role_name: str
    description: str | None


# ---- User
class UserCreate(BaseModel):
    company_id: int | None = None
    employee_id: int | None = None
    role_id: int
    national_id: str = Field(max_length=50)
    username: str = Field(min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)  # plain; hash before saving


class UserUpdate(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=100)
    email: EmailStr | None = None
    role_id: int | None = None
    employee_id: int | None = None


class UserStatusUpdate(BaseModel):
    status: UserStatus


class UserRead(ORMModel):
    user_id: int
    company_id: int | None
    employee_id: int | None
    role_id: int
    national_id: str
    username: str
    email: EmailStr
    status: UserStatus
    status_managed_by: int | None
    last_login: datetime | None
    created_at: datetime
    updated_at: datetime


# ---- Auth / JWT
class LoginRequest(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: str  # user_id
    role: str | None = None
    company_id: int | None = None
    exp: int | None = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


# ---- Transaction PIN
class PinSet(BaseModel):
    pin: str = Field(pattern=r"^\d{4,6}$")  # plain; hash before saving


class PinVerify(BaseModel):
    pin: str = Field(pattern=r"^\d{4,6}$")


class TransactionPinRead(ORMModel):
    pin_id: int
    user_id: int
    failed_attempts: int
    locked_until: datetime | None
    created_at: datetime
    updated_at: datetime


# ---- Audit log
class AuditLogCreate(BaseModel):
    user_id: int | None = None
    action: str = Field(max_length=100)
    table_name: str | None = Field(default=None, max_length=100)
    record_id: int | None = None
    description: str | None = None
    ip_address: str | None = Field(default=None, max_length=45)


class AuditLogRead(ORMModel):
    audit_id: int
    user_id: int | None
    action: str
    table_name: str | None
    record_id: int | None
    description: str | None
    ip_address: str | None
    created_at: datetime
"""

# =====================================================================
FILES["company.py"] = r'''from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import (
    BigInteger, CHAR, CheckConstraint, Date, DateTime, ForeignKey, Identity,
    Numeric, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import (
    Base, BankAccountStatus, CompanyStatus, CreatedAtMixin, EntityStatus,
    ORMModel, TimestampMixin, enum_type,
)


# ====================================================================== MODELS
class Company(TimestampMixin, Base):
    __tablename__ = "company"

    company_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    company_name: Mapped[str] = mapped_column(String(150))
    registration_number: Mapped[str] = mapped_column(String(100), unique=True)
    registration_certificate: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(150), unique=True)
    address: Mapped[str | None] = mapped_column(Text)
    status: Mapped[CompanyStatus] = mapped_column(
        enum_type(CompanyStatus, 20),
        default=CompanyStatus.PENDING,
        server_default=CompanyStatus.PENDING.value,
    )
    approved_by: Mapped[int | None] = mapped_column(
        ForeignKey(
            "user_account.user_id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_company_approved_by",
        ),
        index=True,
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text)

    departments: Mapped[list["Department"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    employees: Mapped[list["Employee"]] = relationship(back_populates="company")


class Department(CreatedAtMixin, Base):
    __tablename__ = "department"
    __table_args__ = (
        UniqueConstraint("company_id", "department_name", name="uq_dept_company"),
    )

    department_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.company_id", ondelete="CASCADE")
    )
    department_name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)

    company: Mapped[Company] = relationship(back_populates="departments")
    employees: Mapped[list["Employee"]] = relationship(back_populates="department")


class Employee(TimestampMixin, Base):
    __tablename__ = "employee"
    __table_args__ = (
        UniqueConstraint("company_id", "employee_number", name="uq_emp_company"),
    )

    employee_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("company.company_id"))
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("department.department_id", ondelete="SET NULL"), index=True
    )
    employee_number: Mapped[str] = mapped_column(String(50))
    national_id: Mapped[str] = mapped_column(String(50), unique=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(150))
    phone: Mapped[str | None] = mapped_column(String(30))
    position: Mapped[str | None] = mapped_column("position", String(100))
    salary: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    employment_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[EntityStatus] = mapped_column(
        enum_type(EntityStatus, 20),
        default=EntityStatus.ACTIVE,
        server_default=EntityStatus.ACTIVE.value,
    )

    company: Mapped[Company] = relationship(back_populates="employees")
    department: Mapped[Department | None] = relationship(back_populates="employees")


class Member(CreatedAtMixin, Base):
    __tablename__ = "member"

    member_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user_account.user_id", ondelete="CASCADE"), unique=True
    )
    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.company_id", ondelete="CASCADE"), index=True
    )
    national_id: Mapped[str] = mapped_column(String(50))
    full_name: Mapped[str] = mapped_column(String(150))
    phone: Mapped[str | None] = mapped_column(String(30))
    address: Mapped[str | None] = mapped_column(Text)
    status: Mapped[EntityStatus] = mapped_column(
        enum_type(EntityStatus, 20),
        default=EntityStatus.ACTIVE,
        server_default=EntityStatus.ACTIVE.value,
    )


class BankAccount(TimestampMixin, Base):
    __tablename__ = "bank_account"
    __table_args__ = (
        UniqueConstraint("bank_name", "account_number", name="uq_bank_acc"),
        CheckConstraint("current_balance >= 0", name="current_balance_nonneg"),
    )

    bank_account_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.company_id", ondelete="CASCADE"), index=True
    )
    bank_name: Mapped[str] = mapped_column(String(150))
    account_name: Mapped[str] = mapped_column(String(150))
    account_number: Mapped[str] = mapped_column(String(100))
    currency: Mapped[str] = mapped_column(CHAR(3), default="RWF", server_default="RWF")
    current_balance: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), default=Decimal("0.00"), server_default="0.00"
    )
    status: Mapped[BankAccountStatus] = mapped_column(
        enum_type(BankAccountStatus, 20),
        default=BankAccountStatus.ACTIVE,
        server_default=BankAccountStatus.ACTIVE.value,
    )


class CompanyLoanRule(Base):
    __tablename__ = "company_loan_rule"
    __table_args__ = (
        CheckConstraint("interest_rate_pct >= 0", name="interest_rate_nonneg"),
        CheckConstraint("punishment_interest_pct >= 0", name="punishment_nonneg"),
        CheckConstraint("min_loan_amount >= 0", name="min_loan_nonneg"),
        CheckConstraint("max_loan_amount >= min_loan_amount", name="max_loan"),
    )

    rule_id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.company_id", ondelete="CASCADE"), unique=True
    )
    set_by_admin: Mapped[int] = mapped_column(
        ForeignKey("user_account.user_id"), index=True
    )
    interest_rate_pct: Mapped[Decimal] = mapped_column(Numeric(7, 4))
    punishment_interest_pct: Mapped[Decimal] = mapped_column(
        Numeric(7, 4), default=Decimal("0.0000"), server_default="0.0000"
    )
    loan_guidelines: Mapped[str] = mapped_column(Text)
    payment_bank_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("bank_account.bank_account_id", ondelete="SET NULL"), index=True
    )
    min_loan_amount: Mapped[Decimal] = mapped_column(
        Numeric(15, 2), default=Decimal("1000.00"), server_default="1000.00"
    )
    max_loan_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


# ===================================================================== SCHEMAS
# ---- Company
class CompanyCreate(BaseModel):
    company_name: str = Field(max_length=150)
    registration_number: str = Field(max_length=100)
    registration_certificate: str  # file path / URL
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = None


class CompanyUpdate(BaseModel):
    company_name: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = None
    registration_certificate: str | None = None


class CompanyReview(BaseModel):
    """SUPER_ADMIN approves / rejects a company."""
    status: CompanyStatus
    rejection_reason: str | None = None


class CompanyRead(ORMModel):
    company_id: int
    company_name: str
    registration_number: str
    registration_certificate: str
    phone: str | None
    email: str | None
    address: str | None
    status: CompanyStatus
    approved_by: int | None
    rejection_reason: str | None
    created_at: datetime
    updated_at: datetime


# ---- Department
class DepartmentCreate(BaseModel):
    company_id: int
    department_name: str = Field(max_length=100)
    description: str | None = None


class DepartmentUpdate(BaseModel):
    department_name: str | None = Field(default=None, max_length=100)
    description: str | None = None


class DepartmentRead(ORMModel):
    department_id: int
    company_id: int
    department_name: str
    description: str | None
    created_at: datetime


# ---- Employee
class EmployeeCreate(BaseModel):
    company_id: int
    department_id: int | None = None
    employee_number: str = Field(max_length=50)
    national_id: str = Field(max_length=50)
    first_name: str = Field(max_length=100)
    last_name: str = Field(max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    position: str | None = Field(default=None, max_length=100)
    salary: Decimal | None = Field(default=None, ge=0)
    employment_date: date | None = None


class EmployeeUpdate(BaseModel):
    department_id: int | None = None
    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    position: str | None = Field(default=None, max_length=100)
    salary: Decimal | None = Field(default=None, ge=0)
    employment_date: date | None = None
    status: EntityStatus | None = None


class EmployeeRead(ORMModel):
    employee_id: int
    company_id: int
    department_id: int | None
    employee_number: str
    national_id: str
    first_name: str
    last_name: str
    email: str | None
    phone: str | None
    position: str | None
    salary: Decimal | None
    employment_date: date | None
    status: EntityStatus
    created_at: datetime
    updated_at: datetime


# ---- Member
class MemberCreate(BaseModel):
    user_id: int
    company_id: int
    national_id: str = Field(max_length=50)
    full_name: str = Field(max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = None


class MemberUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = None
    status: EntityStatus | None = None


class MemberRead(ORMModel):
    member_id: int
    user_id: int
    company_id: int
    national_id: str
    full_name: str
    phone: str | None
    address: str | None
    status: EntityStatus
    created_at: datetime


# ---- Bank account
class BankAccountCreate(BaseModel):
    company_id: int
    bank_name: str = Field(max_length=150)
    account_name: str = Field(max_length=150)
    account_number: str = Field(max_length=100)
    currency: str = Field(default="RWF", min_length=3, max_length=3)


class BankAccountUpdate(BaseModel):
    account_name: str | None = Field(default=None, max_length=150)
    status: BankAccountStatus | None = None


class BankAccountRead(ORMModel):
    bank_account_id: int
    company_id: int
    bank_name: str
    account_name: str
    account_number: str
    currency: str
    current_balance: Decimal
    status: BankAccountStatus
    created_at: datetime
    updated_at: datetime


# ---- Company loan rule
class CompanyLoanRuleCreate(BaseModel):
    company_id: int
    set_by_admin: int
    interest_rate_pct: Decimal = Field(ge=0)
    punishment_interest_pct: Decimal = Field(default=Decimal("0"), ge=0)
    loan_guidelines: str
    payment_bank_account_id: int | None = None
    min_loan_amount: Decimal = Field(default=Decimal("1000"), ge=0)
    max_loan_amount: Decimal = Field(gt=0)


class CompanyLoanRuleUpdate(BaseModel):
    interest_rate_pct: Decimal | None = Field(default=None, ge=0)
    punishment_interest_pct: Decimal | None = Field(default=None, ge=0)
    loan_guidelines: str | None = None
    payment_bank_account_id: int | None = None
    min_loan_amount: Decimal | None = Field(default=None, ge=0)
    max_loan_amount: Decimal | None = Field(default=None, gt=0)


class CompanyLoanRuleRead(ORMModel):
    rule_id: int
    company_id: int
    set_by_admin: int
    interest_rate_pct: Decimal
    punishment_interest_pct: Decimal
    loan_guidelines: str
    payment_bank_account_id: int | None
    min_loan_amount: Decimal
    max_loan_amount: Decimal
    updated_at: datetime
'''

# =====================================================================
FILES["loan.py"] = r"""from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field
from sqlalchemy import (
    BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Identity, Integer,
    Numeric, SmallInteger, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import (
    ApplicationStatus, Base, CollateralStatus, CreatedAtMixin, Decision,
    LoanStatus, ORMModel, PenaltyStatus, ScheduleStatus, TermUnit,
    TimestampMixin, enum_type,
)
from sqlalchemy import func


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
    company_id: int
    member_id: int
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
    collateral_items: list[CollateralRead] = []


# ---- Loan approval
class LoanApprovalCreate(BaseModel):
    application_id: int
    approved_by: int
    decision: Decision
    approved_amount: Decimal | None = Field(default=None, gt=0)
    reason: str | None = None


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
    principal_due: Decimal = Field(default=Decimal("0"), ge=0)
    interest_due: Decimal = Field(default=Decimal("0"), ge=0)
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
"""

# =====================================================================
FILES["payment.py"] = r'''from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field
from sqlalchemy import (
    Boolean, BigInteger, CheckConstraint, DateTime, ForeignKey, Identity,
    Numeric, String, Text, func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import (
    Base, CreatedAtMixin, Direction, ORMModel, PaymentMethodType, PaymentStatus,
    TransactionStatus, TransactionType, enum_type,
)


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
    member_id: int
    payment_method_id: int | None = None
    amount: Decimal = Field(gt=0)
    proof_document: str  # file path / URL
    transaction_reference: str | None = Field(default=None, max_length=100)


class PaymentReview(BaseModel):
    """FINANCE approves / rejects a payment proof."""
    status: PaymentStatus
    rejection_reason: str | None = None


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
'''

# =====================================================================
FILES["credit.py"] = r"""from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Integer, Text, func,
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
"""

# =====================================================================
FILES["broadcast.py"] = r"""from datetime import datetime

from pydantic import BaseModel, Field
from sqlalchemy import (
    BigInteger, DateTime, ForeignKey, Identity, String, Text, UniqueConstraint,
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
    company_id: int
    created_by: int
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
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate FastAPI models/schemas.")
    parser.add_argument(
        "--dir", default="app/models", help="target models folder (default: models)"
    )
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    args = parser.parse_args()

    target = Path(args.dir)
    target.mkdir(parents=True, exist_ok=True)

    for name, content in FILES.items():
        path = target / name
        if path.exists() and not args.force:
            print(f"skipped (exists): {path}  -> use --force to overwrite")
            continue
        path.write_text(content, encoding="utf-8")
        print(f"created: {path}")


if __name__ == "__main__":
    main()
