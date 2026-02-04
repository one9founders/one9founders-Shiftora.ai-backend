from typing import Any, Optional

from fastapi import HTTPException, status


class ShiftoraException(Exception):
    def __init__(self, message: str, details: Optional[Any] = None):
        self.message = message
        self.details = details
        super().__init__(self.message)


class NotFoundError(ShiftoraException):
    pass


class ValidationError(ShiftoraException):
    pass


class AuthenticationError(ShiftoraException):
    pass


class AuthorizationError(ShiftoraException):
    pass


class IntegrationError(ShiftoraException):
    pass


class AgentError(ShiftoraException):
    pass


class RateLimitError(ShiftoraException):
    pass


def raise_not_found(resource: str, identifier: Any = None):
    detail = f"{resource} not found"
    if identifier:
        detail = f"{resource} with id '{identifier}' not found"
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def raise_bad_request(message: str):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)


def raise_unauthorized(message: str = "Not authenticated"):
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=message,
        headers={"WWW-Authenticate": "Bearer"},
    )


def raise_forbidden(message: str = "Access denied"):
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=message)


def raise_conflict(message: str):
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=message)
