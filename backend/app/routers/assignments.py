from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from psycopg import sql

from app.auth import CurrentUser, get_current_user, get_db, require_roles
from app.db import Database
from app.routers.common import (
    can_manage_course,
    ensure_course_manager,
    ensure_course_visible,
    require_row,
    update_fields,
)
from app.schemas import Assignment, AssignmentDetail, AssignmentIn, AssignmentUpdate, Role, Submission, SubmissionIn

router = APIRouter(tags=["assignments"])
StaffUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.TEACHER))]
User = Annotated[CurrentUser, Depends(get_current_user)]

ASSIGNMENT_SQL = """
select a.id, a.course_id, c.code as course_code, a.title, a.description, a.max_marks::float as max_marks, a.due_at,
       stats.enrolled, stats.submitted, stats.late, stats.graded, stats.missing, stats.average_percentage
from public.assignments a
join public.courses c on c.id = a.course_id
cross join lateral (
  select count(e.id) as enrolled,
         count(*) filter (where s.status in ('submitted', 'late', 'graded')) as submitted,
         count(*) filter (where s.is_late) as late,
         count(*) filter (where s.status = 'graded') as graded,
         count(e.id) filter (where coalesce(s.status, 'not_submitted') = 'not_submitted' and a.due_at < now()) as missing,
         round(avg(s.marks_obtained / a.max_marks * 100), 1)::float as average_percentage
  from public.enrollments e
  left join public.assignment_submissions s on s.assignment_id = a.id and s.student_id = e.student_id
  where e.course_id = a.course_id
) stats
"""


@router.get("/courses/{course_id}/assignments", response_model=list[Assignment])
def list_assignments(course_id: UUID, user: User, db: Database = Depends(get_db)) -> list[Assignment]:
    with db.as_user(user.claims) as conn:
        ensure_course_visible(conn, course_id)
        rows = conn.execute(ASSIGNMENT_SQL + " where a.course_id = %s order by a.due_at desc", (course_id,)).fetchall()
    return [Assignment(**r) for r in rows]


@router.post("/courses/{course_id}/assignments", response_model=Assignment, status_code=status.HTTP_201_CREATED)
def create_assignment(course_id: UUID, body: AssignmentIn, user: StaffUser, db: Database = Depends(get_db)) -> Assignment:
    with db.as_user(user.claims) as conn:
        ensure_course_manager(conn, course_id)
        new_id = conn.execute(
            "insert into public.assignments (course_id, title, description, max_marks, due_at)"
            " values (%s, %s, %s, %s, %s) returning id",
            (course_id, body.title, body.description, body.max_marks, body.due_at),
        ).fetchone()["id"]
        return Assignment(**conn.execute(ASSIGNMENT_SQL + " where a.id = %s", (new_id,)).fetchone())


def _detail(conn, assignment_id: UUID) -> AssignmentDetail:
    row = require_row(conn.execute(ASSIGNMENT_SQL + " where a.id = %s", (assignment_id,)).fetchone(), "Assignment")
    manage = can_manage_course(conn, row["course_id"])
    submissions = []
    if manage:
        submissions = conn.execute(
            """
            select st.id as student_id, st.student_code, st.full_name,
                   coalesce(s.status::text, 'not_submitted') as status, s.submitted_at,
                   coalesce(s.is_late, false) as is_late, s.marks_obtained::float as marks_obtained,
                   round(s.marks_obtained / a.max_marks * 100, 1)::float as percentage,
                   coalesce(s.teacher_comments, '') as teacher_comments
            from public.assignments a
            join public.enrollments e on e.course_id = a.course_id
            join public.students st on st.id = e.student_id
            left join public.assignment_submissions s on s.assignment_id = a.id and s.student_id = st.id
            where a.id = %s
            order by st.full_name
            """,
            (assignment_id,),
        ).fetchall()
    return AssignmentDetail(**row, submissions=[Submission(**s) for s in submissions], can_manage=manage)


@router.get("/assignments/{assignment_id}", response_model=AssignmentDetail)
def get_assignment(assignment_id: UUID, user: StaffUser, db: Database = Depends(get_db)) -> AssignmentDetail:
    with db.as_user(user.claims) as conn:
        return _detail(conn, assignment_id)


@router.patch("/assignments/{assignment_id}", response_model=AssignmentDetail)
def update_assignment(
    assignment_id: UUID, body: AssignmentUpdate, user: StaffUser, db: Database = Depends(get_db)
) -> AssignmentDetail:
    changes = update_fields(body)
    if any(v is None for v in changes.values()):
        raise HTTPException(status_code=422, detail="Fields cannot be empty")
    if "due_at" in changes and changes["due_at"].tzinfo is None:
        raise HTTPException(status_code=422, detail="Include a timezone in the deadline")
    with db.as_user(user.claims) as conn:
        if changes:
            query = sql.SQL("update public.assignments set {sets} where id = %(id)s returning id").format(
                sets=sql.SQL(", ").join(sql.SQL("{} = {}").format(sql.Identifier(k), sql.Placeholder(k)) for k in changes)
            )
            require_row(conn.execute(query, {**changes, "id": assignment_id}).fetchone(), "Assignment")
            if "due_at" in changes:
                # Re-evaluate late flags against the new deadline.
                conn.execute(
                    "update public.assignment_submissions set status = status where assignment_id = %s", (assignment_id,)
                )
        return _detail(conn, assignment_id)


@router.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assignment(assignment_id: UUID, user: StaffUser, db: Database = Depends(get_db)) -> Response:
    with db.as_user(user.claims) as conn:
        require_row(
            conn.execute("delete from public.assignments where id = %s returning id", (assignment_id,)).fetchone(),
            "Assignment",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/assignments/{assignment_id}/submissions/{student_id}", response_model=Submission)
def record_submission(
    assignment_id: UUID, student_id: UUID, body: SubmissionIn, user: StaffUser, db: Database = Depends(get_db)
) -> Submission:
    with db.as_user(user.claims) as conn:
        course = require_row(
            conn.execute("select course_id from public.assignments where id = %s", (assignment_id,)).fetchone(),
            "Assignment",
        )
        ensure_course_manager(conn, course["course_id"])
        conn.execute(
            """
            insert into public.assignment_submissions
              (assignment_id, student_id, status, submitted_at, marks_obtained, teacher_comments, recorded_by)
            values (%(a)s, %(s)s, %(status)s, %(at)s, %(marks)s, %(comments)s, auth.uid())
            on conflict (assignment_id, student_id) do update set
              status = excluded.status, submitted_at = excluded.submitted_at,
              marks_obtained = excluded.marks_obtained, teacher_comments = excluded.teacher_comments,
              recorded_by = excluded.recorded_by
            """,
            {
                "a": assignment_id,
                "s": student_id,
                "status": body.status,
                "at": body.submitted_at,
                "marks": body.marks_obtained,
                "comments": body.teacher_comments,
            },
        )
        detail = _detail(conn, assignment_id)
    return next(s for s in detail.submissions if s.student_id == student_id)
