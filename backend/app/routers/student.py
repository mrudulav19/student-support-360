from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth import CurrentUser, get_db, require_roles
from app.db import Database
from app.schemas import CourseSummary, Role

router = APIRouter(prefix="/student", tags=["student"])
StudentUser = Annotated[CurrentUser, Depends(require_roles(Role.STUDENT))]


@router.get("/courses", response_model=list[CourseSummary])
def my_courses(user: StudentUser, db: Database = Depends(get_db)) -> list[CourseSummary]:
    with db.as_user(user.claims) as conn:
        rows = conn.execute(
            """
            select c.id, c.code, c.title, c.department, c.semester, c.credits,
                   nullif(tp.full_name, '') as teacher_name,
                   e.status::text as enrollment_status
            from public.enrollments e
            join public.courses c on c.id = e.course_id
            left join public.teachers t on t.id = c.teacher_id
            left join public.profiles tp on tp.id = t.profile_id
            where e.student_id = public.my_student_id()
            order by c.code
            """
        ).fetchall()
    return [CourseSummary(**r) for r in rows]
