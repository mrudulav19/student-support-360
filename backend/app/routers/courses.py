from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from psycopg import sql

from app.auth import CurrentUser, get_current_user, get_db, require_roles
from app.db import Database
from app.routers.common import ensure_course_manager, ensure_course_visible, require_row, update_fields
from app.schemas import (
    Course,
    CourseIn,
    CourseUpdate,
    EnrollRequest,
    Role,
    RosterStudent,
    TeacherOption,
    Term,
    TermIn,
)

router = APIRouter(tags=["courses"])
AdminUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]
StaffUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.TEACHER))]
User = Annotated[CurrentUser, Depends(get_current_user)]


def _set_clause(changes: dict) -> sql.Composed:
    return sql.SQL(", ").join(sql.SQL("{} = {}").format(sql.Identifier(k), sql.Placeholder(k)) for k in changes)


# --- academic terms (semesters) ---------------------------------------------
TERM_SQL = """
select t.id, t.name, t.start_date, t.end_date, t.status::text as status,
       (select count(*) from public.courses c where c.term_id = t.id) as course_count
from public.academic_terms t
"""


@router.get("/terms", response_model=list[Term])
def list_terms(user: User, db: Database = Depends(get_db)) -> list[Term]:
    with db.as_user(user.claims) as conn:
        return [Term(**r) for r in conn.execute(TERM_SQL + " order by t.start_date desc").fetchall()]


@router.post("/terms", response_model=Term, status_code=status.HTTP_201_CREATED)
def create_term(body: TermIn, user: AdminUser, db: Database = Depends(get_db)) -> Term:
    with db.as_user(user.claims) as conn:
        term_id = conn.execute(
            "insert into public.academic_terms (name, start_date, end_date, status)"
            " values (%(name)s, %(start_date)s, %(end_date)s, %(status)s) returning id",
            body.model_dump(),
        ).fetchone()["id"]
        return Term(**conn.execute(TERM_SQL + " where t.id = %s", (term_id,)).fetchone())


@router.put("/terms/{term_id}", response_model=Term)
def update_term(term_id: UUID, body: TermIn, user: AdminUser, db: Database = Depends(get_db)) -> Term:
    with db.as_user(user.claims) as conn:
        require_row(
            conn.execute(
                "update public.academic_terms set name = %(name)s, start_date = %(start_date)s,"
                " end_date = %(end_date)s, status = %(status)s where id = %(id)s returning id",
                {**body.model_dump(), "id": term_id},
            ).fetchone(),
            "Semester",
        )
        return Term(**conn.execute(TERM_SQL + " where t.id = %s", (term_id,)).fetchone())


@router.delete("/terms/{term_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_term(term_id: UUID, user: AdminUser, db: Database = Depends(get_db)) -> Response:
    with db.as_user(user.claims) as conn:
        require_row(conn.execute("delete from public.academic_terms where id = %s returning id", (term_id,)).fetchone(), "Semester")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- teachers ----------------------------------------------------------------
@router.get("/teachers", response_model=list[TeacherOption])
def list_teachers(user: AdminUser, db: Database = Depends(get_db)) -> list[TeacherOption]:
    with db.as_user(user.claims) as conn:
        rows = conn.execute(
            """
            select t.id, p.full_name, p.email, t.department, t.designation
            from public.teachers t join public.profiles p on p.id = t.profile_id
            where p.role = 'teacher'
            order by p.full_name
            """
        ).fetchall()
    return [TeacherOption(**r) for r in rows]


# --- courses -----------------------------------------------------------------
COURSE_SQL = """
select c.id, c.code, c.title, c.department, c.semester, c.credits, c.teacher_id,
       nullif(tp.full_name, '') as teacher_name, c.term_id, t.name as term_name,
       (select count(*) from public.enrollments e where e.course_id = c.id) as enrolled_count,
       public.can_manage_course(c.id) as can_manage
from public.courses c
left join public.teachers tr on tr.id = c.teacher_id
left join public.profiles tp on tp.id = tr.profile_id
left join public.academic_terms t on t.id = c.term_id
"""


@router.get("/courses", response_model=list[Course])
def list_courses(user: User, db: Database = Depends(get_db), term_id: UUID | None = None) -> list[Course]:
    """Administrators: every course. Teachers: courses they teach. Students: courses they take."""
    scope = {
        Role.ADMIN: "true",
        Role.TEACHER: "c.teacher_id = public.my_teacher_id()",
        Role.STUDENT: "public.is_enrolled(public.my_student_id(), c.id)",
    }[user.role]
    query = COURSE_SQL + f" where {scope}"
    params: list[object] = []
    if term_id:
        query += " and c.term_id = %s"
        params.append(term_id)
    with db.as_user(user.claims) as conn:
        return [Course(**r) for r in conn.execute(query + " order by c.code", params).fetchall()]


def _course(conn, course_id: UUID) -> Course:
    return Course(**require_row(conn.execute(COURSE_SQL + " where c.id = %s", (course_id,)).fetchone(), "Course"))


def _check_references(conn, data: dict) -> None:
    if data.get("teacher_id") and not conn.execute(
        "select 1 from public.teachers t join public.profiles p on p.id = t.profile_id"
        " where t.id = %s and p.role = 'teacher'",
        (data["teacher_id"],),
    ).fetchone():
        raise HTTPException(status_code=422, detail="Choose an existing teacher")
    if data.get("term_id") and not conn.execute(
        "select 1 from public.academic_terms where id = %s", (data["term_id"],)
    ).fetchone():
        raise HTTPException(status_code=422, detail="Choose an existing semester")


@router.post("/courses", response_model=Course, status_code=status.HTTP_201_CREATED)
def create_course(body: CourseIn, user: AdminUser, db: Database = Depends(get_db)) -> Course:
    data = body.model_dump()
    with db.as_user(user.claims) as conn:
        _check_references(conn, data)
        query = sql.SQL("insert into public.courses ({cols}) values ({vals}) returning id").format(
            cols=sql.SQL(", ").join(map(sql.Identifier, data)),
            vals=sql.SQL(", ").join(sql.Placeholder(k) for k in data),
        )
        return _course(conn, conn.execute(query, data).fetchone()["id"])


@router.get("/courses/{course_id}", response_model=Course)
def get_course(course_id: UUID, user: User, db: Database = Depends(get_db)) -> Course:
    with db.as_user(user.claims) as conn:
        ensure_course_visible(conn, course_id)
        return _course(conn, course_id)


@router.patch("/courses/{course_id}", response_model=Course)
def update_course(course_id: UUID, body: CourseUpdate, user: AdminUser, db: Database = Depends(get_db)) -> Course:
    changes = update_fields(body)
    for required in ("code", "title", "department", "credits"):
        if required in changes and changes[required] is None:
            raise HTTPException(status_code=422, detail=f"{required.capitalize()} cannot be empty")
    with db.as_user(user.claims) as conn:
        _check_references(conn, changes)
        if changes:
            query = sql.SQL("update public.courses set {sets} where id = %(id)s returning id").format(sets=_set_clause(changes))
            require_row(conn.execute(query, {**changes, "id": course_id}).fetchone(), "Course")
        return _course(conn, course_id)


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: UUID, user: AdminUser, db: Database = Depends(get_db)) -> Response:
    with db.as_user(user.claims) as conn:
        require_row(conn.execute("delete from public.courses where id = %s returning id", (course_id,)).fetchone(), "Course")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- enrollments ---------------------------------------------------------------
@router.get("/courses/{course_id}/students", response_model=list[RosterStudent])
def course_students(course_id: UUID, user: StaffUser, db: Database = Depends(get_db)) -> list[RosterStudent]:
    with db.as_user(user.claims) as conn:
        ensure_course_manager(conn, course_id)
        rows = conn.execute(
            """
            select s.id as student_id, s.student_code, s.full_name, s.email, s.semester,
                   s.account_status::text as account_status, e.status::text as enrollment_status
            from public.enrollments e join public.students s on s.id = e.student_id
            where e.course_id = %s
            order by s.full_name
            """,
            (course_id,),
        ).fetchall()
    return [RosterStudent(**r) for r in rows]


@router.post("/courses/{course_id}/enrollments", response_model=list[RosterStudent])
def enroll_students(course_id: UUID, body: EnrollRequest, user: AdminUser, db: Database = Depends(get_db)) -> list[RosterStudent]:
    with db.as_user(user.claims) as conn:
        require_row(conn.execute("select 1 from public.courses where id = %s", (course_id,)).fetchone(), "Course")
        found = conn.execute(
            "select count(*) as n from public.students s"
            " where s.id = any(%s) and public.student_record_active(s.profile_id)",
            (list(body.student_ids),),
        ).fetchone()["n"]
        if found != len(set(body.student_ids)):
            raise HTTPException(status_code=422, detail="One or more students do not exist")
        conn.execute(
            "insert into public.enrollments (student_id, course_id)"
            " select unnest(%s::uuid[]), %s on conflict (student_id, course_id) do nothing",
            (list(body.student_ids), course_id),
        )
    return course_students(course_id, user, db)


@router.delete("/courses/{course_id}/enrollments/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def unenroll_student(course_id: UUID, student_id: UUID, user: AdminUser, db: Database = Depends(get_db)) -> Response:
    with db.as_user(user.claims) as conn:
        require_row(
            conn.execute(
                "delete from public.enrollments where course_id = %s and student_id = %s returning id",
                (course_id, student_id),
            ).fetchone(),
            "Enrollment",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
