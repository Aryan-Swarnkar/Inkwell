class AppError(Exception):
    """Domain error that maps to the standard REST error response."""

    code: str
    message: str
    status_code: int

    def __init__(self, message: str, *, code: str, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class InvalidNicknameError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="invalid_nickname", status_code=422)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "A valid session is required.") -> None:
        super().__init__(message, code="unauthorized", status_code=401)


class DatabaseUnavailableError(AppError):
    def __init__(self, message: str = "Database is unavailable.") -> None:
        super().__init__(message, code="database_unavailable", status_code=503)


class InvalidSessionError(Exception):
    """Raised when a session cookie is malformed, tampered with, or expired."""


class InvalidClerkTokenError(Exception):
    """Raised when a Clerk Bearer token cannot be verified."""
