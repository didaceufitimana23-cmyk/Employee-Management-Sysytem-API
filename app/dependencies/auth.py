"""FastAPI dependencies: current user, role checks and company scope."""

from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core import exceptions
from app.db.database import get_db
from app.models.auth import UserAccount
from app.models.base import CompanyStatus, RoleName
from app.models.company import Company, Employee
from app.services import auth as auth_service

COOKIE_NAME = "access_token"
bearer_scheme = HTTPBearer(auto_error=False, scheme_name="BearerAuth")


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    db: Session = Depends(get_db),
) -> UserAccount:
    """Resolve the caller from the httponly access token cookie."""
    token = credentials.credentials if credentials is not None else request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not logged in")

    try:
        user = auth_service.get_user_from_token(db, token)
    except auth_service.InvalidToken:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except auth_service.UserNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    except auth_service.InactiveUser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is not active")

    if user.company_id is not None:
        company = db.get(Company, user.company_id)
        if company is None or company.status != CompanyStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Company is not active"
            )

    return user


def require_role(*roles: str):
    """FastAPI dependency factory: only allow the given role names."""

    def checker(user: UserAccount = Depends(get_current_user)) -> UserAccount:
        role_name = user.role.role_name if user.role is not None else None
        if role_name not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return user

    return checker


def get_current_employee(
    db: Session = Depends(get_db),
    user: UserAccount = Depends(get_current_user),
) -> Employee:
    """Return the employee profile of the current user (EMPLOYEE role only)."""
    if user.role is None or user.role.role_name != RoleName.EMPLOYEE.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Employee profile required"
        )
    employee = (
        db.query(Employee)
        .filter(Employee.employee_id == user.employee_id, Employee.company_id == user.company_id)
        .first()
    )
    if employee is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee profile not found")
    return employee


def require_company_scope(user: UserAccount) -> int:
    """Return the tenant (company) scope of the current user."""
    if user.company_id is None and (
        user.role is None or user.role.role_name != RoleName.SUPER_ADMIN.value
    ):
        raise exceptions.Forbidden(detail="User is not attached to a company")
    return user.company_id
