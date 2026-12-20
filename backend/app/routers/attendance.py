import datetime as dt
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.academics import attendance_percentage
from app.auth import CurrentUser, get_db, require_roles
from app.db import Database
from app.routers.common import ensure_course_manager
from app.schemas import (
    AttendanceDay,
    AttendanceSheet,
    AttendanceSheetIn,
    AttendanceSheetRow,
    AttendanceStudentSummary,
    CourseAttendance,
    Role,
)

router = APIRouter(prefix="/courses/{course_id}/attendance", tags=["attendance"])
StaffUser = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN, Role.TEACHER))]


def _sheet(conn, course_id: UUID, day: dt.date) -> AttendanceSheet:
    rows = conn.execute(
        """
        select s.id as student_id, s.student_code, s.full_name, r.status::text as status, coalesce(r.remarks, '') as remarks
        from public.enrollments e
        join public.students s on s.id = e.student_id
        left join public.attendance_records r on r.course_id = e.course_id and r.student_id = s.id and r.date = %s
        where e.course_id = %s
        order by s.full_name
        """,
        (day, course_id),
    ).fetchall()
    return AttendanceSheet(date=day, rows=[AttendanceSheetRow(**r) for r in rows])


@router.get("", response_model=AttendanceSheet)
def get_sheet(
    course_id: UUID, user: StaffUser, db: Database = Depends(get_db), date: Annotated[dt.date | None, Query()] = None
) -> AttendanceSheet:
    with db.as_user(user.claims) as conn:
        ensure_course_manager(conn, course_id)
        return _sheet(conn, course_id, date or dt.date.today())


@router.put("", response_model=AttendanceSheet)
def save_sheet(course_id: UUID, body: AttendanceSheetIn, user: StaffUser, db: Database = Depends(get_db)) -> AttendanceSheet:
    if body.date > dt.date.today():
        raise HTTPException(status_code=422, detail="Attendance cannot be recorded for a future date")
    ids = [r.student_id for r in body.records]
    if len(ids) != len(set(ids)):
        raise HTTPException(status_code=422, detail="Each student can appear only once")
    with db.as_user(user.claims) as conn:
        ensure_course_manager(conn, course_id)
        with conn.cursor() as cur:
            cur.executemany(
                """
                insert into public.attendance_records (course_id, student_id, date, status, remarks, recorded_by)
                values (%s, %s, %s, %s, %s, auth.uid())
                on conflict (course_id, student_id, date) do update set
                  status = excluded.status, remarks = excluded.remarks, recorded_by = excluded.recorded_by
                """,
                [(course_id, r.student_id, body.date, r.status, r.remarks) for r in body.records],
            )
        return _sheet(conn, course_id, body.date)


@router.delete("", response_model=AttendanceSheet)
def clear_day(
    course_id: UUID, user: StaffUser, db: Database = Depends(get_db), date: Annotated[dt.date, Query()] = ...
) -> AttendanceSheet:
    with db.as_user(user.claims) as conn:
        ensure_course_manager(conn, course_id)
        conn.execute("delete from public.attendance_records where course_id = %s and date = %s", (course_id, date))
        return _sheet(conn, course_id, date)


@router.get("/summary", response_model=CourseAttendance)
def course_summary(course_id: UUID, user: StaffUser, db: Database = Depends(get_db)) -> CourseAttendance:
    with db.as_user(user.claims) as conn:
        ensure_course_manager(conn, course_id)
        students = conn.execute(
            """
            select s.id as student_id, s.student_code, s.full_name,
                   count(r.id) filter (where r.status = 'present') as present,
                   count(r.id) filter (where r.status = 'absent') as absent,
                   count(r.id) filter (where r.status = 'leave') as leave
            from public.enrollments e
            join public.students s on s.id = e.student_id
            left join public.attendance_records r on r.course_id = e.course_id and r.student_id = s.id
            where e.course_id = %s
            group by s.id order by s.full_name
            """,
            (course_id,),
        ).fetchall()
        history = conn.execute(
            """
            select date,
                   count(*) filter (where status = 'present') as present,
                   count(*) filter (where status = 'absent') as absent,
                   count(*) filter (where status = 'leave') as leave
            from public.attendance_records where course_id = %s
            group by date order by date desc limit 365
            """,
            (course_id,),
        ).fetchall()
    return CourseAttendance(
        students=[
            AttendanceStudentSummary(**s, percentage=attendance_percentage(s["present"], s["absent"])) for s in students
        ],
        history=[AttendanceDay(**h) for h in history],
    )
