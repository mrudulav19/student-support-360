from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from psycopg import sql

from app.academics import attendance_percentage, student_summary
from app.auth import CurrentUser, get_current_user, get_db, require_roles
from app.db import Database
from app.routers.common import ensure_student_visible, require_row, update_fields
from app.schemas import (
    AccountStatus,
    EnrolledCourse,
    Role,
    StudentAssignment,
    StudentAttendance,
    StudentAttendanceRecord,
    StudentCourseAttendance,
    StudentCreate,
    StudentDetail,
    StudentExamResult,
    StudentListItem,
    StudentUpdate,
)

router = APIRouter(prefix="/students", tags=["students"])
AdminUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]
User = Annotated[CurrentUser, Depends(get_current_user)]

STUDENT_COLUMNS = """
  s.id, s.student_code, s.full_name, s.email, s.program, s.department, s.semester,
  s.enrollment_year, s.account_status::text as account_status, s.profile_id is not null as has_account
"""


@router.get("", response_model=list[StudentListItem])
def list_students(
    user: Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.TEACHER))],
    db: Database = Depends(get_db),
    search: Annotated[str | None, Query(max_length=100)] = None,
    department: Annotated[str | None, Query(max_length=120)] = None,
    semester: Annotated[int | None, Query(ge=1, le=12)] = None,
    account_status: AccountStatus | None = None,
    course_id: UUID | None = None,
) -> list[StudentListItem]:
    """Administrators see every student; teachers see students in their courses (RLS)."""
    where = ["public.student_record_active(s.profile_id)"]
    params: dict[str, object] = {}
    if search:
        where.append("(s.full_name ilike %(q)s or s.email ilike %(q)s or s.student_code ilike %(q)s)")
        params["q"] = f"%{search.strip()}%"
    if department:
        where.append("s.department = %(department)s")
        params["department"] = department
    if semester:
        where.append("s.semester = %(semester)s")
        params["semester"] = semester
    if account_status:
        where.append("s.account_status = %(status)s")
        params["status"] = account_status
    if course_id:
        where.append("exists (select 1 from public.enrollments e where e.student_id = s.id and e.course_id = %(course)s)")
        params["course"] = course_id
    query = sql.SQL("select {cols} from public.students s where {where} order by s.full_name, s.student_code limit 1000").format(
        cols=sql.SQL(STUDENT_COLUMNS), where=sql.SQL(" and ").join(sql.SQL(w) for w in where)
    )
    with db.as_user(user.claims) as conn:
        return [StudentListItem(**r) for r in conn.execute(query, params).fetchall()]


def _detail(conn, user: CurrentUser, student_id: UUID) -> StudentDetail:
    row = require_row(
        conn.execute(
            f"select {STUDENT_COLUMNS} from public.students s"
            " where s.id = %s and public.student_record_active(s.profile_id)",
            (student_id,),
        ).fetchone(),
        "Student",
    )
    courses = conn.execute(
        """
        select c.id, c.code, c.title, nullif(tp.full_name, '') as teacher_name, e.status::text as enrollment_status
        from public.enrollments e
        join public.courses c on c.id = e.course_id
        left join public.teachers t on t.id = c.teacher_id
        left join public.profiles tp on tp.id = t.profile_id
        where e.student_id = %s
        order by c.code
        """,
        (student_id,),
    ).fetchall()
    return StudentDetail(
        **row,
        courses=[EnrolledCourse(**c) for c in courses],
        summary=student_summary(conn, student_id),
        can_edit=user.role == Role.ADMIN,
    )


@router.post("", response_model=StudentDetail, status_code=status.HTTP_201_CREATED)
def create_student(body: StudentCreate, user: AdminUser, db: Database = Depends(get_db)) -> StudentDetail:
    data = body.model_dump()
    if not data["student_code"]:
        data.pop("student_code")
    data["email"] = str(data["email"]).lower()
    columns = list(data)
    query = sql.SQL("insert into public.students ({cols}) values ({vals}) returning id").format(
        cols=sql.SQL(", ").join(map(sql.Identifier, columns)),
        vals=sql.SQL(", ").join(sql.Placeholder(c) for c in columns),
    )
    with db.as_user(user.claims) as conn:
        student_id = conn.execute(query, data).fetchone()["id"]
        return _detail(conn, user, student_id)


@router.get("/{student_id}", response_model=StudentDetail)
def get_student(student_id: UUID, user: User, db: Database = Depends(get_db)) -> StudentDetail:
    with db.as_user(user.claims) as conn:
        return _detail(conn, user, student_id)


@router.patch("/{student_id}", response_model=StudentDetail)
def update_student(student_id: UUID, body: StudentUpdate, user: AdminUser, db: Database = Depends(get_db)) -> StudentDetail:
    changes = update_fields(body)
    for required in ("student_code", "full_name", "email", "program", "department", "account_status"):
        if required in changes and changes[required] is None:
            raise HTTPException(status_code=422, detail=f"{required.replace('_', ' ').capitalize()} cannot be empty")
    with db.as_user(user.claims) as conn:
        current = require_row(
            conn.execute("select profile_id, email from public.students where id = %s", (student_id,)).fetchone(),
            "Student",
        )
        if "email" in changes:
            changes["email"] = str(changes["email"]).lower()
            if current["profile_id"] is not None and changes["email"] != (current["email"] or "").lower():
                raise HTTPException(
                    status_code=422,
                    detail="This student signs in with their email. They change it from their own account.",
                )
        if changes:
            query = sql.SQL("update public.students set {sets} where id = %(id)s").format(
                sets=sql.SQL(", ").join(
                    sql.SQL("{} = {}").format(sql.Identifier(k), sql.Placeholder(k)) for k in changes
                )
            )
            conn.execute(query, {**changes, "id": student_id})
            if "full_name" in changes and current["profile_id"] is not None:
                conn.execute(
                    "update public.profiles set full_name = %s where id = %s",
                    (changes["full_name"], current["profile_id"]),
                )
        return _detail(conn, user, student_id)


@router.get("/{student_id}/assignments", response_model=list[StudentAssignment])
def student_assignments(student_id: UUID, user: User, db: Database = Depends(get_db)) -> list[StudentAssignment]:
    with db.as_user(user.claims) as conn:
        ensure_student_visible(conn, user, student_id)
        rows = conn.execute(
            """
            select a.id, a.course_id, c.code as course_code, c.title as course_title, a.title,
                   a.max_marks::float as max_marks, a.due_at,
                   coalesce(s.status::text, 'not_submitted') as status,
                   coalesce(s.status::text, 'not_submitted') = 'not_submitted' and a.due_at < now() as is_missing,
                   coalesce(s.is_late, false) as is_late, s.submitted_at,
                   s.marks_obtained::float as marks_obtained,
                   round(s.marks_obtained / a.max_marks * 100, 1)::float as percentage,
                   coalesce(s.teacher_comments, '') as teacher_comments
            from public.enrollments e
            join public.assignments a on a.course_id = e.course_id
            join public.courses c on c.id = a.course_id
            left join public.assignment_submissions s on s.assignment_id = a.id and s.student_id = e.student_id
            where e.student_id = %s
            order by a.due_at desc
            """,
            (student_id,),
        ).fetchall()
    return [StudentAssignment(**r) for r in rows]


@router.get("/{student_id}/attendance", response_model=StudentAttendance)
def student_attendance(student_id: UUID, user: User, db: Database = Depends(get_db)) -> StudentAttendance:
    with db.as_user(user.claims) as conn:
        ensure_student_visible(conn, user, student_id)
        per_course = conn.execute(
            """
            select c.id as course_id, c.code as course_code, c.title as course_title,
                   count(*) filter (where r.status = 'present') as present,
                   count(*) filter (where r.status = 'absent') as absent,
                   count(*) filter (where r.status = 'leave') as leave
            from public.enrollments e
            join public.courses c on c.id = e.course_id
            left join public.attendance_records r on r.course_id = e.course_id and r.student_id = e.student_id
            where e.student_id = %s
            group by c.id order by c.code
            """,
            (student_id,),
        ).fetchall()
        records = conn.execute(
            """
            select r.date, r.course_id, c.code as course_code, r.status::text as status, r.remarks
            from public.attendance_records r join public.courses c on c.id = r.course_id
            where r.student_id = %s
            order by r.date desc, c.code
            limit 1000
            """,
            (student_id,),
        ).fetchall()
    courses = [
        StudentCourseAttendance(**c, percentage=attendance_percentage(c["present"], c["absent"])) for c in per_course
    ]
    return StudentAttendance(
        overall_percentage=attendance_percentage(sum(c.present for c in courses), sum(c.absent for c in courses)),
        courses=courses,
        records=[StudentAttendanceRecord(**r) for r in records],
    )


@router.get("/{student_id}/exams", response_model=list[StudentExamResult])
def student_exams(student_id: UUID, user: User, db: Database = Depends(get_db)) -> list[StudentExamResult]:
    with db.as_user(user.claims) as conn:
        ensure_student_visible(conn, user, student_id)
        rows = conn.execute(
            """
            select x.id as exam_id, x.course_id, c.code as course_code, c.title as subject, x.name, x.exam_date,
                   x.max_marks::float as max_marks, r.marks_obtained::float as marks_obtained,
                   round(r.marks_obtained / x.max_marks * 100, 1)::float as percentage,
                   coalesce(r.remarks, '') as remarks
            from public.enrollments e
            join public.exams x on x.course_id = e.course_id
            join public.courses c on c.id = x.course_id
            left join public.exam_results r on r.exam_id = x.id and r.student_id = e.student_id
            where e.student_id = %s
            order by x.exam_date desc, c.code
            """,
            (student_id,),
        ).fetchall()
    return [StudentExamResult(**r) for r in rows]
