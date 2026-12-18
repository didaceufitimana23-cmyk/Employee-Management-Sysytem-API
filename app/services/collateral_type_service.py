"""Collateral types management (SUPER_ADMIN)."""

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.loan import CollateralType


def list_collateral_types(db: Session) -> list[CollateralType]:
    """List all collateral types."""
    return db.query(CollateralType).order_by(CollateralType.collateral_type_id).all()


def get_collateral_type(db: Session, collateral_type_id: int) -> CollateralType:
    """Fetch a collateral type or raise a 404."""
    collateral_type = db.get(CollateralType, collateral_type_id)
    if collateral_type is None:
        raise exceptions.NotFound(detail="Collateral type not found")
    return collateral_type


def create_collateral_type(
    db: Session, *, type_name: str, description: str | None = None
) -> CollateralType:
    """Create a new collateral type (SUPER_ADMIN)."""
    existing = (
        db.query(CollateralType).filter(CollateralType.type_name == type_name).first()
    )
    if existing is not None:
        raise exceptions.Conflict(detail="Collateral type already exists")
    collateral_type = CollateralType(type_name=type_name, description=description)
    db.add(collateral_type)
    db.flush()
    return collateral_type


def update_collateral_type(
    db: Session, collateral_type_id: int, *, type_name: str | None = None, description: str | None = None
) -> CollateralType:
    """Update a collateral type (SUPER_ADMIN)."""
    collateral_type = get_collateral_type(db, collateral_type_id)
    if type_name is not None:
        collateral_type.type_name = type_name
    if description is not None:
        collateral_type.description = description
    return collateral_type
