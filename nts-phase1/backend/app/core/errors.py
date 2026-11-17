"""Domain errors mapped to HTTP responses."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class NTSError(Exception):
    status_code = 400

    def __init__(self, message: str, *, code: str | None = None, extra: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.__class__.__name__
        self.extra = extra or {}


class NotFoundError(NTSError):
    status_code = 404


class ConflictError(NTSError):
    status_code = 409


class ValidationFailure(NTSError):
    status_code = 422


class NotImplementedYet(NTSError):
    status_code = 501


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(NTSError)
    async def _nts_error(_: Request, exc: NTSError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code, **exc.extra},
        )
