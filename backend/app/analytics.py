"""Dashboard analytics (Milestone 3).

Every query runs under the caller's RLS, so a student only ever sees their own
records and a teacher only the courses they teach. The numbers are computed from
raw rows in Python with the definitions in docs/ACADEMIC_RULES.md, which are the
same ones the student profile summary uses (app/academics.py).
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from psycopg import Connection

from app.academics import attendance_percentage
from app.schemas import (
    AcademicSummary,
    ActivityItem,
    AnalyticsFilters,
    AssignmentPoint,
    AttendancePoint,
    ClassAssignmentPoint,
    ClassExamPoint,
    ClassStats,
    ExamPoint,
    FilterCourse,
    FilterTerm,
    MissingByAssignment,
    ProgressPoint,
    StudentDashboard,
    StudentPerformance,
    TeachingDashboard,
    UpcomingDeadline,
)

# Overall academic performance: weighted mean of the parts that have data.
OVERALL_WEIGHTS = {"assignments": 0.4, "exams": 0.4, "attendance": 0.2}
# Performance bands shown as visual indicators.
GOOD_FROM = 75.0
SATISFACTORY_FROM = 50.0
# "Students requiring attention" on the teacher dashboard. Milestone 4 replaces
# these fixed thresholds with the configurable early-warning engine.
ATTENTION_ATTENDANCE_BELOW = 75.0
ATTENTION_AVERAGE_BELOW = 50.0
ATTENTION_MISSING_AT_LEAST = 2
RECENT_ACTIVITY_LIMIT = 10


# ---------------------------------------------------------------------------
# Raw rows
# ---------------------------------------------------------------------------


@dataclass
class Work:
    student_id: UUID
    assignment_id: UUID
    title: str
    course_code: str
    max_marks: float
    due_at: datetime
    status: str
    submitted_at: datetime | None
    marks: float | None
    is_late: bool

    @property
    def submitted(self) -> bool:
        return self.status in ("submitted", "late", "graded")

    def missing(self, now: datetime) -> bool:
        return self.status == "not_submitted" and self.due_at < now

    @property
    def percentage(self) -> float | None:
        return None if self.marks is None else self.marks / self.max_marks * 100


@dataclass
class Result:
    student_id: UUID
    exam_id: UUID
    name: str
    course_code: str
    max_marks: float
    exam_date: date
    marks: float | None

    @property
    def percentage(self) -> float | None:
        return None if self.marks is None else self.marks / self.max_marks * 100


@dataclass
class Attendance:
    student_id: UUID
    day: date
    status: str
    course_code: str


@dataclass
class Facts:
    work: list[Work]
    results: list[Result]
    attendance: list[Attendance]
    names: dict[UUID, str]
    students: list[dict]


def _f(value) -> float | None:
    return None if value is None else float(value)


def _avg(values) -> float | None:
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 1) if values else None


def _pct(part: int, whole: int) -> float | None:
    return round(part / whole * 100, 1) if whole else None


STUDENT_PAIRS = """
pairs as (
  select e.student_id, e.course_id
  from public.enrollments e
  join public.courses c on c.id = e.course_id
  where e.student_id = %(sid)s
    and (%(term)s::uuid is null or c.term_id = %(term)s::uuid)
    and (%(course)s::uuid is null or c.id = %(course)s::uuid)
)
"""

CLASS_PAIRS = """
pairs as (
  select e.student_id, e.course_id
  from public.enrollments e
  join public.courses c on c.id = e.course_id
  join public.students s on s.id = e.student_id
  where e.status = 'active'
    and public.student_record_active(s.profile_id)
    and (not %(own)s or c.teacher_id = public.my_teacher_id())
    and (%(term)s::uuid is null or c.term_id = %(term)s::uuid)
    and (%(course)s::uuid is null or c.id = %(course)s::uuid)
)
"""


def _load_facts(conn: Connection, pairs_sql: str, params: dict) -> Facts:
    work = conn.execute(
        f"""
        with {pairs_sql}
        select p.student_id, a.id as assignment_id, a.title, c.code as course_code, a.max_marks, a.due_at,
               coalesce(s.status::text, 'not_submitted') as status, s.submitted_at, s.marks_obtained,
               coalesce(s.is_late, false) as is_late
        from pairs p
        join public.assignments a on a.course_id = p.course_id
        join public.courses c on c.id = p.course_id
        left join public.assignment_submissions s on s.assignment_id = a.id and s.student_id = p.student_id
        order by a.due_at, a.title
        """,
        params,
    ).fetchall()
    results = conn.execute(
        f"""
        with {pairs_sql}
        select p.student_id, e.id as exam_id, e.name, c.code as course_code, e.max_marks, e.exam_date,
               r.marks_obtained
        from pairs p
        join public.exams e on e.course_id = p.course_id
        join public.courses c on c.id = p.course_id
        left join public.exam_results r on r.exam_id = e.id and r.student_id = p.student_id
        order by e.exam_date, e.name
        """,
        params,
    ).fetchall()
    attendance = conn.execute(
        f"""
        with {pairs_sql}
        select r.student_id, r.date, r.status::text as status, c.code as course_code
        from public.attendance_records r
        join pairs p on p.student_id = r.student_id and p.course_id = r.course_id
        join public.courses c on c.id = r.course_id
        order by r.date
        """,
        params,
    ).fetchall()
    names = conn.execute(
        f"""
        with {pairs_sql}
        select s.id, s.full_name, s.student_code,
               string_agg(distinct c.code, ', ' order by c.code) as course_codes
        from pairs p
        join public.students s on s.id = p.student_id
        join public.courses c on c.id = p.course_id
        group by s.id
        order by s.full_name
        """,
        params,
    ).fetchall()
    facts = Facts(
        work=[
            Work(r["student_id"], r["assignment_id"], r["title"], r["course_code"], float(r["max_marks"]),
                 r["due_at"], r["status"], r["submitted_at"], _f(r["marks_obtained"]), r["is_late"])
            for r in work
        ],
        results=[
            Result(r["student_id"], r["exam_id"], r["name"], r["course_code"], float(r["max_marks"]),
                   r["exam_date"], _f(r["marks_obtained"]))
            for r in results
        ],
        attendance=[Attendance(r["student_id"], r["date"], r["status"], r["course_code"]) for r in attendance],
        names={r["id"]: r["full_name"] for r in names},
        students=names,
    )
    return facts


def _filters(conn: Connection, courses_sql: str, params: dict) -> AnalyticsFilters:
    rows = conn.execute(
        f"""
        select c.id, c.code, c.title, c.term_id, t.name as term_name, t.start_date
        from public.courses c
        left join public.academic_terms t on t.id = c.term_id
        where {courses_sql}
        order by c.code
        """,
        params,
    ).fetchall()
    terms: dict[UUID, tuple] = {}
    for r in rows:
        if r["term_id"] is not None:
            terms[r["term_id"]] = (r["term_name"], r["start_date"])
    return AnalyticsFilters(
        courses=[FilterCourse(id=r["id"], code=r["code"], title=r["title"], term_id=r["term_id"]) for r in rows],
        terms=[
            FilterTerm(id=tid, name=name)
            for tid, (name, _) in sorted(terms.items(), key=lambda kv: kv[1][1], reverse=True)
        ],
    )


# ---------------------------------------------------------------------------
# Calculations (pure functions, unit-tested in tests/test_m3_analytics.py)
# ---------------------------------------------------------------------------


def overall_performance(assignment_avg: float | None, exam_avg: float | None, attendance: float | None) -> float | None:
    parts = {"assignments": assignment_avg, "exams": exam_avg, "attendance": attendance}
    available = {k: v for k, v in parts.items() if v is not None}
    if not available:
        return None
    weight = sum(OVERALL_WEIGHTS[k] for k in available)
    return round(sum(v * OVERALL_WEIGHTS[k] for k, v in available.items()) / weight, 1)


def performance_band(value: float | None) -> str | None:
    if value is None:
        return None
    if value >= GOOD_FROM:
        return "good"
    if value >= SATISFACTORY_FROM:
        return "satisfactory"
    return "needs_improvement"


def summarise(work: list[Work], results: list[Result], attendance: list[Attendance], now: datetime) -> AcademicSummary:
    present = sum(1 for a in attendance if a.status == "present")
    absent = sum(1 for a in attendance if a.status == "absent")
    taken = [r for r in results if r.marks is not None]
    return AcademicSummary(
        total_assignments=len(work),
        submitted_assignments=sum(1 for w in work if w.submitted),
        missing_assignments=sum(1 for w in work if w.missing(now)),
        late_submissions=sum(1 for w in work if w.is_late),
        assignment_average=_avg(w.percentage for w in work),
        attendance_sessions=len(attendance),
        present=present,
        absent=absent,
        leave=sum(1 for a in attendance if a.status == "leave"),
        attendance_percentage=attendance_percentage(present, absent),
        exams_taken=len(taken),
        exam_average=_avg(r.percentage for r in taken),
    )


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def attendance_trend(attendance: list[Attendance]) -> list[AttendancePoint]:
    weeks: dict[date, dict[str, int]] = defaultdict(lambda: {"present": 0, "absent": 0, "leave": 0})
    for a in attendance:
        weeks[week_start(a.day)][a.status] += 1
    return [
        AttendancePoint(week_start=w, **c, percentage=attendance_percentage(c["present"], c["absent"]))
        for w, c in sorted(weeks.items())
    ]


def progress(work: list[Work], results: list[Result], attendance: list[Attendance], today: date) -> list[ProgressPoint]:
    """Running (cumulative) averages at the end of each week that has any record."""
    dates = [w.due_at.date() for w in work if w.marks is not None]
    dates += [r.exam_date for r in results if r.marks is not None]
    dates += [a.day for a in attendance]
    if not dates:
        return []
    points = []
    week = week_start(min(dates))
    while week <= week_start(today):
        end = week + timedelta(days=6)
        a_avg = _avg(w.percentage for w in work if w.marks is not None and w.due_at.date() <= end)
        e_avg = _avg(r.percentage for r in results if r.marks is not None and r.exam_date <= end)
        upto = [a for a in attendance if a.day <= end]
        att = attendance_percentage(
            sum(1 for a in upto if a.status == "present"), sum(1 for a in upto if a.status == "absent")
        )
        points.append(
            ProgressPoint(
                week_start=week,
                assignment_average=a_avg,
                exam_average=e_avg,
                attendance_percentage=att,
                overall=overall_performance(a_avg, e_avg, att),
            )
        )
        week += timedelta(days=7)
    return points


def recent_activity(facts: Facts, now: datetime, with_names: bool) -> list[ActivityItem]:
    items: list[tuple[datetime, ActivityItem]] = []

    def who(student_id: UUID) -> str:
        return f"{facts.names.get(student_id, 'Student')}: " if with_names else ""

    def at(day: date) -> datetime:
        return datetime(day.year, day.month, day.day, tzinfo=timezone.utc)

    for w in facts.work:
        when = w.submitted_at
        if w.marks is not None:
            kind, text = "graded", f"{w.title}: {w.marks:g}/{w.max_marks:g} ({w.percentage:.0f}%)"
        elif w.submitted:
            kind, text = ("late" if w.is_late else "submitted"), f"{w.title} submitted" + (" late" if w.is_late else "")
        elif w.missing(now):
            kind, text, when = "missing", f"{w.title} was not submitted by the deadline", w.due_at
        else:
            continue
        when = when or w.due_at
        items.append((when, ActivityItem(kind=kind, date=when.date(), course_code=w.course_code, text=who(w.student_id) + text)))
    for r in facts.results:
        if r.marks is not None:
            items.append((at(r.exam_date), ActivityItem(
                kind="exam", date=r.exam_date, course_code=r.course_code,
                text=who(r.student_id) + f"{r.name}: {r.marks:g}/{r.max_marks:g} ({r.percentage:.0f}%)",
            )))
    for a in facts.attendance:
        if a.status == "absent":
            items.append((at(a.day), ActivityItem(
                kind="absent", date=a.day, course_code=a.course_code, text=who(a.student_id) + "Marked absent",
            )))
    items.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in items[:RECENT_ACTIVITY_LIMIT]]


def attention_reasons(summary: AcademicSummary) -> list[str]:
    reasons = []
    if summary.attendance_percentage is not None and summary.attendance_percentage < ATTENTION_ATTENDANCE_BELOW:
        reasons.append(f"Attendance {summary.attendance_percentage:.1f}% (below {ATTENTION_ATTENDANCE_BELOW:g}%)")
    if summary.missing_assignments >= ATTENTION_MISSING_AT_LEAST:
        reasons.append(f"{summary.missing_assignments} missing assignments")
    if summary.assignment_average is not None and summary.assignment_average < ATTENTION_AVERAGE_BELOW:
        reasons.append(f"Assignment average {summary.assignment_average:.1f}% (below {ATTENTION_AVERAGE_BELOW:g}%)")
    if summary.exam_average is not None and summary.exam_average < ATTENTION_AVERAGE_BELOW:
        reasons.append(f"Exam average {summary.exam_average:.1f}% (below {ATTENTION_AVERAGE_BELOW:g}%)")
    return reasons


# ---------------------------------------------------------------------------
# Dashboards
# ---------------------------------------------------------------------------


def student_dashboard(
    conn: Connection, student_id: UUID, term_id: UUID | None, course_id: UUID | None, now: datetime | None = None
) -> StudentDashboard:
    now = now or datetime.now(timezone.utc)
    params = {"sid": student_id, "term": term_id, "course": course_id}
    facts = _load_facts(conn, STUDENT_PAIRS, params)
    summary = summarise(facts.work, facts.results, facts.attendance, now)
    overall = overall_performance(summary.assignment_average, summary.exam_average, summary.attendance_percentage)
    filters = _filters(
        conn, "c.id in (select course_id from public.enrollments where student_id = %(sid)s)", {"sid": student_id}
    )
    return StudentDashboard(
        filters=filters,
        summary=summary,
        overall_performance=overall,
        performance_band=performance_band(overall),
        upcoming=[
            UpcomingDeadline(assignment_id=w.assignment_id, title=w.title, course_code=w.course_code,
                             due_at=w.due_at, max_marks=w.max_marks, status=w.status)
            for w in facts.work if w.due_at >= now
        ],
        assignment_chart=[
            AssignmentPoint(assignment_id=w.assignment_id, title=w.title, course_code=w.course_code,
                            due_at=w.due_at, status="missing" if w.missing(now) else w.status,
                            percentage=None if w.percentage is None else round(w.percentage, 1))
            for w in facts.work if w.due_at < now or w.marks is not None
        ],
        attendance_trend=attendance_trend(facts.attendance),
        exam_chart=[
            ExamPoint(exam_id=r.exam_id, name=r.name, course_code=r.course_code, exam_date=r.exam_date,
                      percentage=round(r.percentage, 1))
            for r in facts.results if r.percentage is not None
        ],
        progress=progress(facts.work, facts.results, facts.attendance, now.date()),
        recent_activity=recent_activity(facts, now, with_names=False),
    )


def teaching_dashboard(
    conn: Connection, own_courses_only: bool, term_id: UUID | None, course_id: UUID | None, now: datetime | None = None
) -> TeachingDashboard:
    now = now or datetime.now(timezone.utc)
    params = {"own": own_courses_only, "term": term_id, "course": course_id}
    facts = _load_facts(conn, CLASS_PAIRS, params)
    filters = _filters(conn, "(not %(own)s or c.teacher_id = public.my_teacher_id())", {"own": own_courses_only})

    by_student_work: dict[UUID, list[Work]] = defaultdict(list)
    by_student_results: dict[UUID, list[Result]] = defaultdict(list)
    by_student_att: dict[UUID, list[Attendance]] = defaultdict(list)
    for w in facts.work:
        by_student_work[w.student_id].append(w)
    for r in facts.results:
        by_student_results[r.student_id].append(r)
    for a in facts.attendance:
        by_student_att[a.student_id].append(a)

    students = []
    for row in facts.students:
        sid = row["id"]
        s = summarise(by_student_work[sid], by_student_results[sid], by_student_att[sid], now)
        overall = overall_performance(s.assignment_average, s.exam_average, s.attendance_percentage)
        students.append(
            StudentPerformance(
                student_id=sid, full_name=row["full_name"], student_code=row["student_code"],
                course_codes=row["course_codes"], assignment_average=s.assignment_average,
                attendance_percentage=s.attendance_percentage, exam_average=s.exam_average,
                missing_assignments=s.missing_assignments, late_submissions=s.late_submissions,
                overall_performance=overall, performance_band=performance_band(overall),
                reasons=attention_reasons(s),
            )
        )

    class_summary = summarise(facts.work, facts.results, facts.attendance, now)
    past_due = [w for w in facts.work if w.due_at < now]

    per_assignment: dict[UUID, list[Work]] = defaultdict(list)
    for w in facts.work:
        per_assignment[w.assignment_id].append(w)
    per_exam: dict[UUID, list[Result]] = defaultdict(list)
    for r in facts.results:
        per_exam[r.exam_id].append(r)

    return TeachingDashboard(
        filters=filters,
        stats=ClassStats(
            total_students=len(students),
            assignment_average=class_summary.assignment_average,
            attendance_average=class_summary.attendance_percentage,
            exam_average=class_summary.exam_average,
            overall_average=overall_performance(
                class_summary.assignment_average, class_summary.exam_average, class_summary.attendance_percentage
            ),
            missing_assignments=class_summary.missing_assignments,
            students_with_missing=sum(1 for s in students if s.missing_assignments > 0),
            late_submissions=class_summary.late_submissions,
            submission_rate=_pct(sum(1 for w in past_due if w.submitted), len(past_due)),
            students_requiring_attention=sum(1 for s in students if s.reasons),
        ),
        students=students,
        missing_by_assignment=[
            MissingByAssignment(assignment_id=aid, title=ws[0].title, course_code=ws[0].course_code,
                                due_at=ws[0].due_at, missing=sum(1 for w in ws if w.missing(now)), expected=len(ws))
            for aid, ws in per_assignment.items() if ws[0].due_at < now
        ],
        assignment_chart=[
            ClassAssignmentPoint(
                assignment_id=aid, title=ws[0].title, course_code=ws[0].course_code, due_at=ws[0].due_at,
                average=_avg(w.percentage for w in ws),
                submission_rate=_pct(sum(1 for w in ws if w.submitted), len(ws)),
            )
            for aid, ws in per_assignment.items() if ws[0].due_at < now or any(w.marks is not None for w in ws)
        ],
        attendance_trend=attendance_trend(facts.attendance),
        exam_chart=[
            ClassExamPoint(
                exam_id=eid, name=rs[0].name, course_code=rs[0].course_code, exam_date=rs[0].exam_date,
                average=_avg(r.percentage for r in rs),
                highest=max(scores) if scores else None,
                lowest=min(scores) if scores else None,
                results_entered=len(scores), expected=len(rs),
            )
            for eid, rs in per_exam.items()
            for scores in [[round(r.percentage, 1) for r in rs if r.percentage is not None]]
        ],
        progress=progress(facts.work, facts.results, facts.attendance, now.date()),
        recent_activity=recent_activity(facts, now, with_names=True),
    )
