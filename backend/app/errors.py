"""Domain errors and their HTTP translation into the response envelope."""

import logging
from collections.abc import Sequence

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.schemas.common import ApiError, ErrorEnvelope

logger = logging.getLogger("fitness_os")


class AppError(Exception):
    def __init__(
        self, code: str, message: str, status: int = 400, hints: Sequence[str] = ()
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.hints = list(hints)


class NotFoundError(AppError):
    def __init__(self, what: str) -> None:
        super().__init__("not_found", f"{what} not found.", 404)


def error_response(status: int, code: str, message: str, hints: Sequence[str] = ()) -> JSONResponse:
    body = ErrorEnvelope(error=ApiError(code=code, message=message, hints=list(hints)))
    return JSONResponse(status_code=status, content=body.model_dump())


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return error_response(exc.status, exc.code, exc.message, exc.hints)

    @app.exception_handler(RequestValidationError)
    def handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        hints = []
        for err in exc.errors():
            where = ".".join(str(part) for part in err["loc"] if part != "body")
            reason = str(err["msg"]).removeprefix("Value error, ")
            hints.append(f"{where}: {reason}" if where else reason)
        return error_response(422, "invalid_input", "Some fields are not valid.", hints)

    @app.exception_handler(HTTPException)
    def handle_http(_: Request, exc: HTTPException) -> JSONResponse:
        return error_response(exc.status_code, "http_error", str(exc.detail))


class UnexpectedErrorMiddleware:
    """Turn a crash into the error envelope.

    An exception handler for `Exception` would run outside every added middleware, so the response
    would carry no CORS header and the browser could not tell a crash from a stopped API.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def track(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, receive, track)
        except Exception:
            if started:
                raise
            logger.exception("Unhandled error on %s %s", scope["method"], scope["path"])
            response = error_response(
                500, "internal_error", "Something went wrong. See the server log."
            )
            await response(scope, receive, send)
