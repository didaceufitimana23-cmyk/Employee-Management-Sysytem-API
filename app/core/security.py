"""Password hashing and password policy helpers."""

import bcrypt

from app.core import exceptions

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 72  # bcrypt only considers the first 72 bytes


def hash_password(password: str) -> str:
    """Hash a password with bcrypt (raw text is never stored)."""
    return bcrypt.hashpw(
        password.encode("utf-8"), bcrypt.gensalt()
    ).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check a plain text password against a bcrypt hash."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def validate_password_strength(password: str) -> None:
    """Raise a BusinessRuleError when the password is too weak."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise exceptions.BusinessRuleError(
            detail=f"Password must be at least {MIN_PASSWORD_LENGTH} characters long"
        )
    if len(password.encode("utf-8")) > MAX_PASSWORD_LENGTH:
        raise exceptions.BusinessRuleError(
            detail=f"Password must be at most {MAX_PASSWORD_LENGTH} characters long"
        )
