"""User management endpoints (ADMIN scoped to the company, SUPER_ADMIN sees all)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.auth import UserAccount, UserRead, UserStatusUpdate, UserUpdate
from app.models.pagination import Page
from app.services import user_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Users"])

DbSession = Annotated[Session, Depends(get_db)]
AdminUser = Annotated[UserAccount, Depends(require_role("ADMIN", "SUPER_ADMIN"))]
CompanyAdmin = Annotated[UserAccount, Depends(require_role("ADMIN"))]
CurrentUser = Annotated[UserAccount, Depends(get_current_user)]


class UserCreateData(BaseModel):
    employee_id: int | None = None
    role_name: str  # HR | EMPLOYEE
    national_id: str = Field(max_length=50)
    username: str = Field(min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)  # bcrypt limit is 72 bytes


@router.get("/users", response_model=Page[UserRead])
def list_users(
    db: DbSession,
    user: AdminUser,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List users of the ADMIN's company (SUPER_ADMIN sees all)."""
    company_id = user.company_id if user.role.role_name != "SUPER_ADMIN" else None
    users = user_service.list_users(db, company_id=company_id)
    return paginate(
        [to_read(user_account, UserRead) for user_account in users],
        limit=limit,
        offset=offset,
    )


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreateData, db: DbSession, user: CompanyAdmin):
    """Create an HR or EMPLOYEE user inside the ADMIN's company."""
    created = user_service.create_user(
        db,
        company_id=user.company_id,
        employee_id=data.employee_id,
        role_name=data.role_name,
        national_id=data.national_id,
        username=data.username,
        email=data.email,
        password=data.password,
    )
    return to_read(created, UserRead)


@router.get("/users/{user_id}", response_model=UserRead)
def get_user(user_id: int, db: DbSession, user: CurrentUser):
    """Fetch a user, scoped to the caller's company (SUPER_ADMIN may see all)."""
    company_id = user.company_id if user.role.role_name != "SUPER_ADMIN" else None
    found = user_service.get_user(db, user_id, company_id=company_id)
    return to_read(found, UserRead)


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(user_id: int, data: UserUpdate, db: DbSession, user: CompanyAdmin):
    """Update a user (username / email / role / employee link)."""
    user_service.get_user(db, user_id, company_id=user.company_id)
    updated = user_service.update_user(
        db,
        user_id,
        company_id=user.company_id,
        username=data.username,
        email=data.email,
        role_id=data.role_id,
        employee_id=data.employee_id,
    )
    return to_read(updated, UserRead)


@router.patch("/users/{user_id}/status", response_model=UserRead)
def update_user_status(user_id: int, data: UserStatusUpdate, db: DbSession, user: CompanyAdmin):
    """Set the status of a user (ACTIVE / INACTIVE / LOCKED)."""
    user_service.get_user(db, user_id, company_id=user.company_id)
    updated = user_service.update_user_status(
        db,
        user_id=user_id,
        status=data.status,
        managed_by=user.user_id,
    )
    return to_read(updated, UserRead)
