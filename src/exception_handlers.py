"""Global exception handlers and error response schemas."""

import logging
from typing import Union

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.schemas import ErrorResponse

logger = logging.getLogger(__name__)


def validation_exception_handler(
    request: Request, exc: Union[RequestValidationError, Exception]
) -> JSONResponse:
    """Handle Pydantic validation errors."""
    if isinstance(exc, RequestValidationError):
        errors = exc.errors()
        logger.warning(
            f"Validation error for {request.method} {request.url.path}: {errors}"
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=ErrorResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                error="validation_error",
                message="Request validation failed",
                details={
                    "field_errors": [
                        {
                            "field": ".".join(str(x) for x in err["loc"][1:]),
                            "message": err["msg"],
                        }
                        for err in errors
                    ]
                },
            ).model_dump(),
        )
    # Fallback for non-validation errors
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error="internal_server_error",
            message="An unexpected error occurred",
        ).model_dump(),
    )


def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unexpected exceptions."""
    logger.error(
        f"Unhandled exception for {request.method} {request.url.path}", exc_info=exc
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error="internal_server_error",
            message="An unexpected error occurred",
        ).model_dump(),
    )
