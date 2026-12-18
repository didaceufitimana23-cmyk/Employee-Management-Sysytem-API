"""Audit log endpoints (ADMIN company scoped, SUPER_ADMIN all)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import require_role
from app.models.auth import AuditLogRead
from app.models.pagination import Page
from app.services import audit_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["AuditLogs"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/audit-logs", response_model=Page[AuditLogRead])
def list_audit_logs(
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN", "SUPER_ADMIN")),
    user_id: int | None = None,
    action: str | None = None,
    table_name: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List audit log entries with filters."""
    company_id = user.company_id if user.role.role_name != "SUPER_ADMIN" else None
    logs = audit_service.list_audit_logs(
        db,
        company_id=company_id,
        user_id=user_id,
        action=action,
        table_name=table_name,
    )
    return paginate(
        [to_read(log, AuditLogRead) for log in logs], limit=limit, offset=offset
    )
