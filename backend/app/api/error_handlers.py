"""Turn every error into ``{"code", "message"}`` JSON. No stack traces leak."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import INTERNAL_ERROR_BODY, AppError

logger = logging.getLogger(__name__)

_HTTP_MESSAGES: dict[int, tuple[str, str]] = {
    404: ("not_found", "This address doesn't exist. Check the link and try again."),
    405: ("method_not_allowed", "This action isn't allowed here."),
}


async def _app_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    return JSONResponse(status_code=exc.status_code, content=exc.to_body())


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    code, message = _HTTP_MESSAGES.get(
        exc.status_code, ("http_error", "The request couldn't be completed. Please try again.")
    )
    return JSONResponse(status_code=exc.status_code, content={"code": code, "message": message})


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(part) for part in first.get("loc", ()) if part != "body")
    detail = f' Check the "{field}" field.' if field else ""
    return JSONResponse(
        status_code=422,
        content={
            "code": "invalid_request",
            "message": f"Some of the information sent was missing or invalid.{detail}",
        },
    )


async def _unhandled_error(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled_error", exc_info=exc)
    return JSONResponse(status_code=500, content=INTERNAL_ERROR_BODY)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(Exception, _unhandled_error)
