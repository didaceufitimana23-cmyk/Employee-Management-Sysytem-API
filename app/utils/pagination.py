"""Pagination helpers shared by the collection endpoints."""

from app.models.pagination import Page

DEFAULT_LIMIT = 20
MAX_LIMIT = 100


def paginate[T](items: list[T], *, limit: int = DEFAULT_LIMIT, offset: int = 0) -> Page[T]:
    """Wrap a list into a :class:`Page` (``items`` + ``total``)."""
    total = len(items)
    return Page[T](items=items[offset : offset + limit], total=total)
