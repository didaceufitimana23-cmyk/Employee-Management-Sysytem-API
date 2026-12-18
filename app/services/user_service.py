"""User management: listing, creation, updates and status changes."""

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.auth import Role, UserAccount
from app.models.base import UserStatus
from app.models.company import Employee
from app.services import audit_service

COMPANY_ROLES = {"HR", "EMPLOYEE"}


def list_users(db: Session, *, company_id: int | None = None) -> list[UserAccount]:
    """List users, scoped to a company (None -> all, for SUPER_ADMIN)."""
    query = db.query(UserAccount)
    if company_id is not None:
        query = query.filter(UserAccount.company_id == company_id)
    return query.order_by(UserAccount.created_at.desc()).all()


def get_user(db: Session, user_id: int, *, company_id: int | None = None) -> UserAccount:
    """Fetch a user by id, optionally scoped to a company (tenant isolation)."""
    user = db.get(UserAccount, user_id)
    if user is None:
        raise exceptions.NotFound(detail="User not found")
    if company_id is not None and user.company_id != company_id:
        raise exceptions.NotFound(detail="User not found")
    return user


def create_user(
    db: Session,
    *,
    company_id: int,
    employee_id: int | None,
    role_name: str,
    national_id: str,
    username: str,
    email: str,
    password: str,
) -> UserAccount:
    """Create an HR or EMPLOYEE user inside a company."""
    if role_name not in COMPANY_ROLES:
        raise exceptions.BusinessRuleError(
            detail="Only HR and EMPLOYEE users can be created here"
        )
    role = db.query(Role).filter(Role.role_name == role_name).first()
    if role is None:
        raise exceptions.BusinessRuleError(detail=f"Role {role_name} is not supported")

    if employee_id is not None:
        employee = db.get(Employee, employee_id)
        if employee is None or employee.company_id != company_id:
            raise exceptions.NotFound(detail="Employee not found")

    from app.core.security import hash_password

    user = UserAccount(
        company_id=company_id,
        employee_id=employee_id,
        role_id=role.role_id,
        national_id=national_id,
        username=username,
        email=email,
        password_hash=hash_password(password),
        status=UserStatus.ACTIVE,
    )
    db.add(user)
    db.flush()
    return user


def update_user(
    db: Session,
    user_id: int,
    *,
    company_id: int | None = None,
    username: str | None = None,
    email: str | None = None,
    role_id: int | None = None,
    employee_id: int | None = None,
) -> UserAccount:
    """Update the profile fields of a user."""
    user = get_user(db, user_id, company_id=company_id)
    if role_id is not None:
        role = db.get(Role, role_id)
        if role is None or role.role_name not in COMPANY_ROLES:
            raise exceptions.BusinessRuleError(detail="Unsupported role for this user")
        user.role_id = role_id
    if employee_id is not None:
        employee = db.get(Employee, employee_id)
        if employee is None or employee.company_id != user.company_id:
            raise exceptions.NotFound(detail="Employee not found")
        user.employee_id = employee_id
    if username is not None:
        user.username = username
    if email is not None:
        user.email = email
    return user


def update_user_status(
    db: Session,
    *,
    user_id: int,
    status: UserStatus,
    managed_by: int | None,
) -> UserAccount:
    """Set the status of a user (ACTIVE / INACTIVE / LOCKED) and who manages it."""
    user = get_user(db, user_id)
    user.status = status
    user.status_managed_by = managed_by
    status_value = status.value if hasattr(status, "value") else str(status)
    audit_service.log_action(
        db,
        user_id=managed_by or user.user_id,
        action=f"user_{status_value.lower()}",
        table_name="user_account",
        record_id=user_id,
        description=f"User {user.email} status -> {status_value}",
    )
    return user
