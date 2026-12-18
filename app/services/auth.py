from datetime import UTC, datetime

import bcrypt
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.auth import Role, UserAccount
from app.models.base import CompanyStatus, RoleName, UserStatus
from app.models.company import Company
from app.utils.token import create_access_token, verify_access_token


# ------------------------------------------------------------------ errors
class UserAlreadyExists(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class InactiveUser(Exception):
    pass


class UserNotFound(Exception):
    pass


class CompanyNotFound(Exception):
    pass


class RoleNotFound(Exception):
    """The roles table is not seeded."""


class CompanyNotActive(Exception):
    """The company of the user is not (or no longer) active."""


class InvalidToken(Exception):
    pass


# ---------------------------------------------------------------- passwords
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


# ------------------------------------------------------------------ queries
def get_user_by_email(db: Session, email: str) -> UserAccount | None:
    return db.query(UserAccount).filter(UserAccount.email == email).first()


# ----------------------------------------------------------------- register
def register_user(
    db: Session,
    *,
    username: str,
    email: str,
    national_id: str,
    password: str,
    company_id: int | None = None,
) -> UserAccount:
    """Public registration always creates an EMPLOYEE."""
    exists = (
        db.query(UserAccount.user_id)
        .filter(
            or_(
                UserAccount.email == email,
                UserAccount.username == username,
                UserAccount.national_id == national_id,
            )
        )
        .first()
    )
    if exists:
        raise UserAlreadyExists()

    if company_id is not None and not db.get(Company, company_id):
        raise CompanyNotFound()

    role = db.query(Role).filter(Role.role_name == RoleName.EMPLOYEE.value).first()
    if not role:
        raise RoleNotFound()

    user = UserAccount(
        company_id=company_id,
        role_id=role.role_id,
        national_id=national_id,
        username=username,
        email=email,
        password_hash=hash_password(password),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:  # two requests racing on the same unique value
        raise UserAlreadyExists()
    return user


# -------------------------------------------------------------------- login
def authenticate_user(db: Session, email: str, password: str) -> UserAccount:
    user = get_user_by_email(db, email)
    if not user or not verify_password(password, user.password_hash):
        raise InvalidCredentials()

    if user.status != UserStatus.ACTIVE:
        raise InactiveUser()

    user.last_login = datetime.now(UTC)
    db.flush()

    if user.company_id is not None:
        company = db.get(Company, user.company_id)
        if company is None or company.status != CompanyStatus.ACTIVE:
            raise CompanyNotActive()

    return user


def create_user_token(user: UserAccount) -> str:
    return create_access_token(data={"sub": user.email})


def change_password(
    db: Session,
    user: UserAccount,
    current_password: str,
    new_password: str,
) -> None:
    """Change the password of the user after verifying the current one."""
    if not verify_password(current_password, user.password_hash):
        raise InvalidCredentials()

    user.password_hash = hash_password(new_password)
    db.flush()


# ------------------------------------------------------------ current user
def get_user_from_token(db: Session, token: str) -> UserAccount:
    email = verify_access_token(token)
    if not email:
        raise InvalidToken()

    user = get_user_by_email(db, email)
    if not user:
        raise UserNotFound()
    if user.status != UserStatus.ACTIVE:
        raise InactiveUser()
    return user
