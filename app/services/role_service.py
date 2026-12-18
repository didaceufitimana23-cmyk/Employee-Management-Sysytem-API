"""Role catalogue queries."""

from sqlalchemy.orm import Session

from app.models.auth import Role


def list_roles(db: Session) -> list[Role]:
    """List all roles (SUPER_ADMIN / ADMIN / FINANCE / MEMBER)."""
    return db.query(Role).order_by(Role.role_id).all()
