"""Audit trail helper."""

from sqlalchemy.orm import Session

from app.models.auth import AuditLog, UserAccount


def list_audit_logs(
    db: Session,
    *,
    company_id: int | None = None,
    user_id: int | None = None,
    action: str | None = None,
    table_name: str | None = None,
) -> list[AuditLog]:
    """List audit log entries, scoped to a company when given."""
    query = db.query(AuditLog)
    if company_id is not None:
        query = (
            db.query(AuditLog)
            .join(UserAccount, UserAccount.user_id == AuditLog.user_id)
            .filter(UserAccount.company_id == company_id)
        )
    if user_id is not None:
        query = query.filter(AuditLog.user_id == user_id)
    if action is not None:
        query = query.filter(AuditLog.action == action)
    if table_name is not None:
        query = query.filter(AuditLog.table_name == table_name)
    return query.order_by(AuditLog.created_at.desc()).all()


def log_action(
    db: Session,
    user_id: int | None,
    action: str,
    table_name: str | None = None,
    record_id: int | None = None,
    description: str | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Write an audit log row for a state changing action."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        table_name=table_name,
        record_id=record_id,
        description=description,
        ip_address=ip_address,
    )
    db.add(entry)
    db.flush()
    return entry
