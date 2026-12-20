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
from app.schemas import Exam, ExamDetail, ExamIn, ExamResultRow, ExamUpdate, ResultIn, Role

router = APIRouter(tags=["exams"])
StaffUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.TEACHER))]
User = Annotated[CurrentUser, Depends(get_current_user)]

EXAM_SQL = """
select x.id, x.course_id, c.code as course_code, c.title as subject, x.name, x.max_marks::float as max_marks,
       x.exam_date, stats.results_entered, stats.enrolled, stats.average_percentage
from public.exams x
join public.courses c on c.id = x.course_id
cross join lateral (
  select count(r.id) as results_entered, count(e.id) as enrolled,
         round(avg(r.marks_obtained / x.max_marks * 100), 1)::float as average_percentage
  from public.enrollments e
  left join public.exam_results r on r.exam_id = x.id and r.student_id = e.student_id
  where e.course_id = x.course_id
) stats
"""


@router.get("/courses/{course_id}/exams", response_model=list[Exam])
def list_exams(course_id: UUID, user: User, db: Database = Depends(get_db)) -> list[Exam]:
    with db.as_user(user.claims) as conn:
        ensure_course_visible(conn, course_id)
        rows = conn.execute(EXAM_SQL + " where x.course_id = %s order by x.exam_date desc", (course_id,)).fetchall()
    return [Exam(**r) for r in rows]


@router.post("/courses/{course_id}/exams", response_model=Exam, status_code=status.HTTP_201_CREATED)
def create_exam(course_id: UUID, body: ExamIn, user: StaffUser, db: Database = Depends(get_db)) -> Exam:
    with db.as_user(user.claims) as conn:
        ensure_course_manager(conn, course_id)
        new_id = conn.execute(
            "insert into public.exams (course_id, name, max_marks, exam_date) values (%s, %s, %s, %s) returning id",
            (course_id, body.name, body.max_marks, body.exam_date),
        ).fetchone()["id"]
        return Exam(**conn.execute(EXAM_SQL + " where x.id = %s", (new_id,)).fetchone())


def _detail(conn, exam_id: UUID) -> ExamDetail:
    row = require_row(conn.execute(EXAM_SQL + " where x.id = %s", (exam_id,)).fetchone(), "Examination")
    manage = can_manage_course(conn, row["course_id"])
    results = []
    if manage:
        results = conn.execute(
            """
            select st.id as student_id, st.student_code, st.full_name, r.marks_obtained::float as marks_obtained,
                   round(r.marks_obtained / x.max_marks * 100, 1)::float as percentage, coalesce(r.remarks, '') as remarks
            from public.exams x
            join public.enrollments e on e.course_id = x.course_id
            join public.students st on st.id = e.student_id
            left join public.exam_results r on r.exam_id = x.id and r.student_id = st.id
            where x.id = %s
            order by st.full_name
            """,
            (exam_id,),
        ).fetchall()
    return ExamDetail(**row, results=[ExamResultRow(**r) for r in results], can_manage=manage)


@router.get("/exams/{exam_id}", response_model=ExamDetail)
def get_exam(exam_id: UUID, user: StaffUser, db: Database = Depends(get_db)) -> ExamDetail:
    with db.as_user(user.claims) as conn:
        return _detail(conn, exam_id)


@router.patch("/exams/{exam_id}", response_model=ExamDetail)
def update_exam(exam_id: UUID, body: ExamUpdate, user: StaffUser, db: Database = Depends(get_db)) -> ExamDetail:
    changes = update_fields(body)
    if any(v is None for v in changes.values()):
        raise HTTPException(status_code=422, detail="Fields cannot be empty")
    with db.as_user(user.claims) as conn:
        if changes:
            query = sql.SQL("update public.exams set {sets} where id = %(id)s returning id").format(
                sets=sql.SQL(", ").join(sql.SQL("{} = {}").format(sql.Identifier(k), sql.Placeholder(k)) for k in changes)
            )
            require_row(conn.execute(query, {**changes, "id": exam_id}).fetchone(), "Examination")
        return _detail(conn, exam_id)


@router.delete("/exams/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exam(exam_id: UUID, user: StaffUser, db: Database = Depends(get_db)) -> Response:
    with db.as_user(user.claims) as conn:
        require_row(conn.execute("delete from public.exams where id = %s returning id", (exam_id,)).fetchone(), "Examination")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _course_of(conn, exam_id: UUID) -> UUID:
    row = require_row(conn.execute("select course_id from public.exams where id = %s", (exam_id,)).fetchone(), "Examination")
    return row["course_id"]


@router.put("/exams/{exam_id}/results/{student_id}", response_model=ExamResultRow)
def record_result(
    exam_id: UUID, student_id: UUID, body: ResultIn, user: StaffUser, db: Database = Depends(get_db)
) -> ExamResultRow:
    with db.as_user(user.claims) as conn:
        ensure_course_manager(conn, _course_of(conn, exam_id))
        conn.execute(
            """
            insert into public.exam_results (exam_id, student_id, marks_obtained, remarks, recorded_by)
            values (%s, %s, %s, %s, auth.uid())
            on conflict (exam_id, student_id) do update set
              marks_obtained = excluded.marks_obtained, remarks = excluded.remarks, recorded_by = excluded.recorded_by
            """,
            (exam_id, student_id, body.marks_obtained, body.remarks),
        )
        detail = _detail(conn, exam_id)
    return next(r for r in detail.results if r.student_id == student_id)


@router.delete("/exams/{exam_id}/results/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_result(exam_id: UUID, student_id: UUID, user: StaffUser, db: Database = Depends(get_db)) -> Response:
    with db.as_user(user.claims) as conn:
        ensure_course_manager(conn, _course_of(conn, exam_id))
        require_row(
            conn.execute(
                "delete from public.exam_results where exam_id = %s and student_id = %s returning id", (exam_id, student_id)
            ).fetchone(),
            "Result",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
