"""Custom application exception classes."""


class CodePilotError(Exception):
    """Base application error with safe user-facing detail."""

    def __init__(self, message: str, status_code: int = 500, error_code: str = "INTERNAL_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code


class ValidationError(CodePilotError):
    """Raised when user-submitted input fails validation."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=400, error_code="VALIDATION_ERROR")


class ResourceNotFoundError(CodePilotError):
    """Raised when a requested debugging session does not exist."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=404, error_code="NOT_FOUND")


class SandboxUnavailableError(CodePilotError):
    """Raised when Docker sandbox is unavailable."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=503, error_code="SANDBOX_UNAVAILABLE")
