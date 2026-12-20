from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from psycopg import Connection

from app.auth import CurrentUser
from app.schemas import Role


def not_found(what: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} not found")


def require_row(row: Any, what: str) -> Any:
    if row is None:
        raise not_found(what)
    return row


def can_manage_course(conn: Connection, course_id: UUID) -> bool:
    return bool(conn.execute("select public.can_manage_course(%s) as ok", (course_id,)).fetchone()["ok"])


def ensure_course_visible(conn: Connection, course_id: UUID) -> None:
    row = conn.execute("select public.can_view_course(%s) as ok", (course_id,)).fetchone()
    if not row["ok"]:
        raise not_found("Course")


def ensure_course_manager(conn: Connection, course_id: UUID) -> None:
    exists = conn.execute("select 1 from public.courses where id = %s", (course_id,)).fetchone()
    if exists is None:
        raise not_found("Course")
    if not can_manage_course(conn, course_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the course teacher or an administrator can do this")


def ensure_student_visible(conn: Connection, user: CurrentUser, student_id: UUID) -> None:
    row = conn.execute(
        "select 1 from public.students s where s.id = %s and public.student_record_active(s.profile_id)",
        (student_id,),
    ).fetchone()
    if row is None:
        raise not_found("Student")


def update_fields(body: Any) -> dict[str, Any]:
    """Fields the client actually sent (so explicit nulls clear a value)."""
    return body.model_dump(exclude_unset=True)


def is_staff(user: CurrentUser) -> bool:
    return user.role in (Role.ADMIN, Role.TEACHER)
