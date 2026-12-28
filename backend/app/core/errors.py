"""One shape for every error the API sends back (design Part 8)."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger("medalert")


class AppError(Exception):
    """A problem the person should be told about. Services raise it."""

    def __init__(self, status: int, code: str, message: str, fields: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.fields = fields or {}


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    fields: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = {
        "code": code,
        "message": message,
        "fields": fields or {},
        "request_id": request.state.request_id,
    }
    return JSONResponse({"error": body}, status_code=status, headers=headers)


def add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def app_error(request: Request, error: AppError) -> JSONResponse:
        return error_response(request, error.status, error.code, error.message, error.fields)

    @app.exception_handler(HTTPException)
    def http_error(request: Request, error: HTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(error.status_code, "http_error")
        return error_response(request, error.status_code, code, str(error.detail), headers=error.headers)

    @app.exception_handler(RequestValidationError)
    def form_error(request: Request, error: RequestValidationError) -> JSONResponse:
        problems = error.errors()
        if any(problem["type"] == "json_invalid" for problem in problems):
            return error_response(request, 400, "bad_request", "Something was wrong with that request.")
        # Only the box name and the message are sent back, never what the person typed.
        fields = {".".join(str(part) for part in p["loc"][1:]) or "body": p["msg"] for p in problems}
        return error_response(request, 422, "invalid_form", "Please check the marked boxes.", fields)
