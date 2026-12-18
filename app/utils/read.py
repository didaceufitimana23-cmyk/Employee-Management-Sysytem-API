"""Shared response helpers."""


from pydantic import BaseModel


def to_read(model, schema_cls: type[BaseModel]) -> BaseModel:
    """Convert a SQLAlchemy ORM object into its Pydantic *Read schema instance."""
    return schema_cls.model_validate(model)
