"""Dashboard endpoints (platform | admin | employee)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core import exceptions
from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.auth import UserAccount
from app.services import dashboard_service

router = APIRouter(prefix="/api", tags=["Dashboard"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[UserAccount, Depends(get_current_user)]

_ALLOWED_SCOPES = {"platform", "admin", "employee"}


@router.get("/dashboard/{scope}")
def get_dashboard(scope: str, db: DbSession, user: CurrentUser):
    """Return dashboard counters and sums for the given scope."""
    if scope not in _ALLOWED_SCOPES:
        raise exceptions.BusinessRuleError(detail="Invalid dashboard scope")

    role_name = user.role.role_name if user.role is not None else None
    allowed = {
        "platform": {"SUPER_ADMIN"},
        "admin": {"ADMIN", "HR"},
        "employee": {"EMPLOYEE"},
    }
    if role_name not in allowed[scope]:
        raise exceptions.Forbidden(detail="You do not have permission to view this dashboard")

    return dashboard_service.get_dashboard(db, scope=scope, user=user)
