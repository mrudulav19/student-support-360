"""Dashboard analytics (Milestone 3).

- GET /api/analytics/me                     a student's own dashboard
- GET /api/analytics/students/{student_id}  a student's dashboard, for their teachers and administrators
- GET /api/analytics/teaching               class dashboard: a teacher's courses, or every course for an administrator

Every endpoint accepts optional term_id and course_id filters.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.analytics import class_student_ids, student_dashboard, teaching_dashboard
from app.auth import CurrentUser, get_db, require_roles
from app.db import Database
from app.routers.common import ensure_student_visible, not_found
from app.schemas import Role, StudentDashboard, TeachingDashboard
from app.warnings import refresh

router = APIRouter(prefix="/analytics", tags=["analytics"])
StudentUser = Annotated[CurrentUser, Depends(require_roles(Role.STUDENT))]
StaffUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.TEACHER))]
TermFilter = Annotated[UUID | None, Query(description="Only courses in this academic term (semester)")]
CourseFilter = Annotated[UUID | None, Query(description="Only this course (subject)")]


def _check_filters(conn, term_id: UUID | None, course_id: UUID | None) -> None:
    if term_id and conn.execute("select 1 from public.academic_terms where id = %s", (term_id,)).fetchone() is None:
        raise not_found("Term")
    if course_id:
        row = conn.execute("select public.can_view_course(%s) as ok", (course_id,)).fetchone()
        if not row["ok"]:
            raise not_found("Course")


@router.get("/me", response_model=StudentDashboard)
def my_dashboard(
    user: StudentUser, term_id: TermFilter = None, course_id: CourseFilter = None, db: Database = Depends(get_db)
) -> StudentDashboard:
    with db.as_user(user.claims) as conn:
        row = conn.execute("select public.my_student_id() as id").fetchone()
        if row["id"] is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No student record is linked to this account")
        _check_filters(conn, term_id, course_id)
        return student_dashboard(conn, row["id"], term_id, course_id)


@router.get("/students/{student_id}", response_model=StudentDashboard)
def student_dashboard_for_staff(
    student_id: UUID,
    user: StaffUser,
    term_id: TermFilter = None,
    course_id: CourseFilter = None,
    db: Database = Depends(get_db),
) -> StudentDashboard:
    with db.as_user(user.claims) as conn:
        ensure_student_visible(conn, user, student_id)
        _check_filters(conn, term_id, course_id)
        return student_dashboard(conn, student_id, term_id, course_id)


@router.get("/teaching", response_model=TeachingDashboard)
def class_dashboard(
    user: StaffUser, term_id: TermFilter = None, course_id: CourseFilter = None, db: Database = Depends(get_db)
) -> TeachingDashboard:
    own = user.role == Role.TEACHER
    with db.as_user(user.claims) as conn:
        _check_filters(conn, term_id, course_id)
        ids = class_student_ids(conn, own, term_id, course_id)
    if ids:  # keep the early-warning results behind "requiring attention" current
        with db.system() as conn:
            refresh(conn, ids)
    with db.as_user(user.claims) as conn:
        return teaching_dashboard(conn, own, term_id, course_id)
