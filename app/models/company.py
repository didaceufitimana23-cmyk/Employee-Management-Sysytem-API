from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import (
    CHAR,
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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import (
    BankAccountStatus,
    Base,
    CompanyStatus,
    CreatedAtMixin,
    EntityStatus,
    ORMModel,
    TimestampMixin,
    enum_type,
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
    registration_number: str | None = Field(default=None, max_length=100)
    registration_certificate: str  # file path / URL
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = None
    admin_username: str = Field(min_length=3, max_length=100)
    admin_email: EmailStr
    admin_national_id: str = Field(max_length=50)
    admin_password: str = Field(min_length=8, max_length=72)  # plain; hashed before saving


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
    punishment_interest_pct: Decimal = Field(default=Decimal(0), ge=0)
    loan_guidelines: str
    payment_bank_account_id: int | None = None
    min_loan_amount: Decimal = Field(default=Decimal(1000), ge=0)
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
