"""Application errors with a stable machine code and a human message.

Every error that reaches a client is rendered as ``{"code": ..., "message": ...}``.
Messages say what happened and what to do next; they never contain stack traces.
"""

from __future__ import annotations


class AppError(Exception):
    """Base class for errors that are safe to show to users."""

    status_code: int = 400
    code: str = "bad_request"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code

    def to_body(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class NotImplementedYetError(AppError):
    """A known feature that is not built yet (HTTP 501)."""

    status_code = 501
    code = "not_implemented"


INTERNAL_ERROR_BODY: dict[str, str] = {
    "code": "internal_error",
    "message": "Something went wrong on our side. Please try again in a moment.",
}
