"""Maps database errors to clear HTTP responses."""

import psycopg
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

FRIENDLY_CONSTRAINTS = {
    "students_email_key": "Another student already uses this email",
    "students_student_code_key": "Another student already uses this student ID",
    "courses_code_key": "Another course already uses this code",
    "academic_terms_name_key": "A semester with this name already exists",
    "enrollments_student_id_course_id_key": "The student is already enrolled in this course",
}


def _message(exc: psycopg.Error, fallback: str) -> str:
    diag = exc.diag
    if diag.constraint_name and diag.constraint_name in FRIENDLY_CONSTRAINTS:
        return FRIENDLY_CONSTRAINTS[diag.constraint_name]
    return fallback


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(psycopg.errors.InsufficientPrivilege)
    async def insufficient_privilege(_: Request, __: Exception) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": "Not permitted"})

    @app.exception_handler(psycopg.errors.UniqueViolation)
    async def unique_violation(_: Request, exc: psycopg.Error) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT, content={"detail": _message(exc, "This record already exists")}
        )

    @app.exception_handler(psycopg.errors.CheckViolation)
    async def check_violation(_: Request, exc: psycopg.Error) -> JSONResponse:
        # Raised by our validation triggers (custom message) or table CHECK constraints.
        detail = exc.diag.message_primary or "Invalid value"
        if detail.startswith("new row for relation"):
            detail = f"Invalid value ({exc.diag.constraint_name})"
        return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": detail})

    @app.exception_handler(psycopg.errors.ForeignKeyViolation)
    async def foreign_key_violation(_: Request, exc: psycopg.Error) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": "A referenced record does not exist"},
        )
