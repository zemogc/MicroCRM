from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm.exc import StaleDataError
from starlette.exceptions import HTTPException as StarletteHTTPException
import logging

logger = logging.getLogger(__name__)

async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle HTTP exceptions keeping their detail and headers (WWW-Authenticate, Retry-After...)"""
    if exc.status_code >= 500:
        logger.error(f"HTTP {exc.status_code} on {request.url}: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.__class__.__name__,
            "detail": exc.detail,
            "path": request.url.path
        },
        headers=getattr(exc, "headers", None)
    )

def _clean_validation_message(message: str) -> str:
    # Pydantic prefixes custom validator errors with "Value error, "
    return message.removeprefix("Value error, ")

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle Pydantic validation errors (422)"""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": " -> ".join(str(loc) for loc in error["loc"]),
            "message": _clean_validation_message(error["msg"]),
            "type": error["type"]
        })

    logger.warning(f"Validation error on {request.url}: {errors}")

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "ValidationError",
            # Readable summary so clients can show it directly
            "detail": "; ".join(e["message"] for e in errors) or "Invalid request data",
            "errors": errors,
            "path": request.url.path
        }
    )

async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    """Handle database errors without exposing SQL details"""
    logger.error(f"Database error on {request.url}: {str(exc)}")

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "DatabaseError",
            "detail": "An error occurred while processing your request",
            "path": request.url.path
        }
    )

async def stale_data_exception_handler(request: Request, exc: StaleDataError):
    """The row was deleted by another request between reading it and saving the change (404).

    E.g. a collaborator moves a task in the Kanban while the owner deletes it: the UPDATE
    matches no row and SQLAlchemy raises StaleDataError, which reached the client as a 500.
    """
    logger.warning(f"Row deleted concurrently on {request.url}: {exc}")

    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "error": "NotFound",
            "detail": "The resource no longer exists",
            "path": request.url.path
        }
    )

async def overflow_exception_handler(request: Request, exc: OverflowError):
    """A number the database cannot store (e.g. an id over 2**63 - 1 on SQLite) is bad input (422)"""
    logger.warning(f"Out of range value on {request.url}: {exc}")

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "ValidationError",
            "detail": "Un valor numérico está fuera del rango permitido",
            "path": request.url.path
        }
    )

async def general_exception_handler(request: Request, exc: Exception):
    """Handle all other exceptions"""
    logger.error(f"Unexpected error on {request.url}: {str(exc)}", exc_info=True)

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "InternalServerError",
            "detail": "An unexpected error occurred",
            "path": request.url.path
        }
    )
