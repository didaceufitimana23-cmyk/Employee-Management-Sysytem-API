from datetime import datetime

from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import (
    Base,
    CreatedAtMixin,
    ORMModel,
    TimestampMixin,
    UserStatus,
    enum_type,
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
