"""Collateral type endpoints (SUPER_ADMIN manages the catalogue)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.loan import (
    CollateralTypeCreate,
    CollateralTypeRead,
    CollateralTypeUpdate,
)
from app.models.pagination import Page
from app.services import collateral_type_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["CollateralTypes"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/collateral-types", response_model=Page[CollateralTypeRead])
def list_collateral_types(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List all collateral types."""
    types = collateral_type_service.list_collateral_types(db)
    return paginate(
        [to_read(collateral_type, CollateralTypeRead) for collateral_type in types],
        limit=limit,
        offset=offset,
    )


@router.post("/collateral-types", response_model=CollateralTypeRead, status_code=status.HTTP_201_CREATED)
def create_collateral_type(
    data: CollateralTypeCreate,
    db: Session = Depends(get_db),
    user=Depends(require_role("SUPER_ADMIN")),
):
    """Create a collateral type (SUPER_ADMIN)."""
    return to_read(collateral_type_service.create_collateral_type(db, type_name=data.type_name, description=data.description), CollateralTypeRead)


@router.patch("/collateral-types/{collateral_type_id}", response_model=CollateralTypeRead)
def update_collateral_type(
    collateral_type_id: int,
    data: CollateralTypeUpdate,
    db: Session = Depends(get_db),
    user=Depends(require_role("SUPER_ADMIN")),
):
    """Update a collateral type (SUPER_ADMIN)."""
    return to_read(collateral_type_service.update_collateral_type(db, collateral_type_id, type_name=data.type_name, description=data.description), CollateralTypeRead)
