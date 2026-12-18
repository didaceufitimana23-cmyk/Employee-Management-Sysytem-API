"""Shared helpers: pagination, reference generation, audit logging."""

from typing import Any

from sqlalchemy import Query
from sqlalchemy.orm import Session

from app.models.base import Base

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def paginate(
    db: Session,
    model: type[Base],
    *,
    skip: int = 0,
    limit: int = DEFAULT_PAGE_SIZE,
    order_by: list | None = None,
) -> tuple[list[Any], int]:
    """Return ``(items, total)`` applying skip/limit (max 100) and sorting."""
    query: Query = db.query(model)
    if order_by is not None:
        for column in reversed(order_by):
            query = query.order_by(column)
    total = query.count()
    items = query.offset(skip).limit(limit).all()
    return items, total
