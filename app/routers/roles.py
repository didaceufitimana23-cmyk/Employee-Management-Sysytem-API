"""Role catalogue endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import require_role
from app.models.auth import RoleRead
from app.models.pagination import Page
from app.services import role_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Roles"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/roles", response_model=Page[RoleRead])
def list_roles(
    db: Session = Depends(get_db),
    user=Depends(require_role("SUPER_ADMIN")),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List all roles of the platform (SUPER_ADMIN only)."""
    roles = role_service.list_roles(db)
    return paginate(
        [to_read(role, RoleRead) for role in roles], limit=limit, offset=offset
    )
