"""Generic paginated response envelope."""

from pydantic import BaseModel


class Page[T](BaseModel):
    """A page of results plus the total number of matching rows."""

    items: list[T]
    total: int
