"""Shared academic calculations. Every query runs under the caller's RLS, so a
teacher only ever sees the part of a student's record from their own courses.

Definitions (documented in docs/ACADEMIC_RULES.md):
- Submitted assignment: status submitted, late or graded.
- Missing assignment: deadline has passed and nothing was submitted.
- Late submission: submitted after the deadline (kept even once graded).
- Assignment / exam average: mean of (marks obtained / maximum marks x 100) over marked work.
- Attendance percentage: present / (present + absent) x 100. Approved leave is excluded.
"""

from uuid import UUID

from psycopg import Connection

from app.schemas import AcademicSummary

SUMMARY_SQL = """
with my_courses as (
  select course_id from public.enrollments where student_id = %(sid)s
),
work as (
  select a.max_marks, a.due_at, s.status, s.marks_obtained, coalesce(s.is_late, false) as is_late
  from public.assignments a
  join my_courses c on c.course_id = a.course_id
  left join public.assignment_submissions s on s.assignment_id = a.id and s.student_id = %(sid)s
),
att as (
  select r.status from public.attendance_records r
  join my_courses c on c.course_id = r.course_id
  where r.student_id = %(sid)s
),
results as (
  select r.marks_obtained, e.max_marks from public.exam_results r
  join public.exams e on e.id = r.exam_id
  join my_courses c on c.course_id = e.course_id
  where r.student_id = %(sid)s
)
select
  (select count(*) from work) as total_assignments,
  (select count(*) from work where status in ('submitted', 'late', 'graded')) as submitted_assignments,
  (select count(*) from work where coalesce(status, 'not_submitted') = 'not_submitted' and due_at < now())
    as missing_assignments,
  (select count(*) from work where is_late) as late_submissions,
  (select round(avg(marks_obtained / max_marks * 100), 1)::float from work where marks_obtained is not null)
    as assignment_average,
  (select count(*) from att) as attendance_sessions,
  (select count(*) from att where status = 'present') as present,
  (select count(*) from att where status = 'absent') as absent,
  (select count(*) from att where status = 'leave') as leave,
  (select count(*) from results) as exams_taken,
  (select round(avg(marks_obtained / max_marks * 100), 1)::float from results) as exam_average
"""


def attendance_percentage(present: int, absent: int) -> float | None:
    counted = present + absent
    return round(present / counted * 100, 1) if counted else None


def student_summary(conn: Connection, student_id: UUID) -> AcademicSummary:
    row = conn.execute(SUMMARY_SQL, {"sid": student_id}).fetchone()
    return AcademicSummary(**row, attendance_percentage=attendance_percentage(row["present"], row["absent"]))
