from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.response import error_response

async def handle_validation_error(request: Request, exc: RequestValidationError):
    """422: request body / query params failed Pydantic validation."""
    simple_errors = []
    for error in exc.errors():
        # error["loc"] looks like ("body", "email") -> we want just "email"
        field_name = ".".join(str(part) for part in error["loc"] if part != "body")
        simple_errors.append({"field": field_name, "message": error["msg"]})

    return error_response(
        message="Validation failed: please check your input",
        status_code=422,
        errors=simple_errors,
    )

async def handle_http_error(request: Request, exc: StarletteHTTPException):
    """404 (wrong URL), 405 (wrong method) and any HTTPException we raise."""
    response = error_response(message=str(exc.detail), status_code=exc.status_code)
    if exc.headers:  # e.g. "Retry-After" for 429 (Step 5.4)
        response.headers.update(exc.headers)
    return response


async def handle_unexpected_error(request: Request, exc: Exception):
    """500: a bug or crash we did not expect. Hide details from the user."""
    print(f"Unexpected error on {request.method} {request.url.path}: {exc}")
    return error_response(
        message="Internal Server Error: something went wrong, please try again later",
        status_code=500,
    )