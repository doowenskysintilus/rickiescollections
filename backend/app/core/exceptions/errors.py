"""Transport-independent application errors."""


class ApplicationError(Exception):
    """A safe, expected error that can cross the API boundary."""

    def __init__(self, code: str, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class NotFoundError(ApplicationError):
    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(
            code="resource_not_found",
            message=f"{resource} was not found.",
            status_code=404,
        )
        self.resource = resource
        self.identifier = identifier
