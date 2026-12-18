"""Domain (business) exceptions.

Services raise these instead of HTTPExceptions so that routers stay thin.
The exception handlers registered in ``app.main`` translate them into clean
JSON error responses with the right status code.
"""


class AppException(Exception):
    """Base class for all domain errors."""

    status_code: int = 400
    default_detail: str = "Business rule violated"

    def __init__(self, detail: str | None = None) -> None:
        """Initialise the error with an optional human readable detail."""
        super().__init__(detail or self.default_detail)
        self.detail = detail or self.default_detail


class NotFound(AppException):
    """The requested resource does not exist (or is outside the tenant scope)."""

    status_code: int = 404


class Conflict(AppException):
    """The request conflicts with the current state of the resource."""

    status_code: int = 409


class Forbidden(AppException):
    """The caller is not allowed to perform the action."""

    status_code: int = 403


class BusinessRuleError(AppException):
    """The payload breaks a business rule (validation done in the service layer)."""

    status_code: int = 400


class InvalidPin(BusinessRuleError):
    """The transaction PIN is wrong or the PIN is locked."""

    status_code: int = 400


class InactiveUser(Forbidden):
    """The user (or its company) is not allowed to act."""

    status_code: int = 403
