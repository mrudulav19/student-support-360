from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import CurrentUser, get_db, require_roles
from app.db import Database
from app.schemas import CourseSummary, Role, RosterEntry

router = APIRouter(prefix="/teacher", tags=["teacher"])
TeacherUser = Annotated[CurrentUser, Depends(require_roles(Role.TEACHER))]


@router.get("/courses", response_model=list[CourseSummary])
def my_courses(user: TeacherUser, db: Database = Depends(get_db)) -> list[CourseSummary]:
    with db.as_user(user.claims) as conn:
        rows = conn.execute(
            """
            select c.id, c.code, c.title, c.department, c.semester, c.credits,
                   (select count(*) from public.enrollments e
                     where e.course_id = c.id and e.status = 'active') as enrolled_count
            from public.courses c
            where c.teacher_id = public.my_teacher_id()
            order by c.code
            """
        ).fetchall()
    return [CourseSummary(**r) for r in rows]


@router.get("/courses/{course_id}/students", response_model=list[RosterEntry])
def course_roster(course_id: UUID, user: TeacherUser, db: Database = Depends(get_db)) -> list[RosterEntry]:
    with db.as_user(user.claims) as conn:
        owns = conn.execute(
            "select 1 from public.courses where id = %s and teacher_id = public.my_teacher_id()", (course_id,)
        ).fetchone()
        if owns is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
        rows = conn.execute(
            """
            select s.id as student_id, s.student_code, p.full_name, p.email, s.semester,
                   s.account_status::text as account_status, e.status::text as enrollment_status
            from public.enrollments e
            join public.students s on s.id = e.student_id
            join public.profiles p on p.id = s.profile_id
            where e.course_id = %s
            order by p.full_name
            """,
            (course_id,),
        ).fetchall()
    return [RosterEntry(**r) for r in rows]
