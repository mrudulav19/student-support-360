"""Early warning engine (Milestone 4).

A transparent, rules-based score. Every rule that fires adds points and a
plain-language reason; nothing is hidden or learned. The rules, their points
and the thresholds are documented in docs/EARLY_WARNING.md, and every threshold
is configurable by an administrator (table public.warning_settings).

    category = Support Recommended  if score >= support_recommended_score
                                    and at least support_min_areas areas
                                    (assignments, attendance, exams) are flagged
             = Needs Attention      if score >= needs_attention_score
             = On Track             otherwise

Single events never reach a warning on their own: one missing assignment scores
nothing, and averages need at least `min_results` marks. Warnings are indicators
for supportive intervention, not predictions of dropout.

Evaluation reads every active course of a student, so it runs on the database
owner's connection (Database.system). The results are written to
public.student_warnings and read back under RLS: only the student's teachers and
administrators can see them.
"""

from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb

from app.analytics import Attendance, Result, Work, _load_facts

CATEGORY_LABELS = {
    "on_track": "On Track",
    "needs_attention": "Needs Attention",
    "support_recommended": "Support Recommended",
}

SUGGESTED_ACTIONS = {
    "support_recommended": (
        "Arrange a supportive conversation with the student to understand their circumstances "
        "and identify appropriate academic assistance."
    ),
    "needs_attention": (
        "Check in with the student about the areas below and offer practical help, such as a study plan, "
        "extra practice or a reminder about upcoming deadlines."
    ),
    "on_track": "No action needed. Keep encouraging the student.",
}

AREA_SUGGESTIONS = {
    "attendance": "Ask, without judgement, whether anything is making it hard to attend, and agree how to catch up on missed classes.",
    "assignments": "Agree a realistic plan and dates for the missing or late work, and check the student understands the tasks.",
    "exams": "Offer revision support, such as going through the last paper together or pointing to tutoring.",
}


@dataclass(frozen=True)
class Settings:
    attendance_threshold: float = 75
    attendance_severe: float = 60
    min_attendance_sessions: int = 5
    recent_days: int = 14
    repeated_absences: int = 3
    missing_assignments: int = 2
    missing_assignments_severe: int = 4
    late_submissions: int = 3
    assignment_benchmark: float = 50
    exam_benchmark: float = 50
    min_results: int = 2
    decline_points: float = 10
    needs_attention_score: int = 2
    support_recommended_score: int = 6
    support_min_areas: int = 2

    @classmethod
    def from_row(cls, row: dict) -> "Settings":
        values = {}
        for name, default in asdict(cls()).items():
            value = row[name]
            values[name] = float(value) if isinstance(default, float) else int(value)
        return cls(**values)


@dataclass
class Indicator:
    code: str
    area: str  # assignments | attendance | exams
    points: int
    reason: str


@dataclass
class Evaluation:
    category: str
    score: int
    indicators: list[Indicator] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)

    @property
    def areas(self) -> set[str]:
        return {i.area for i in self.indicators if i.points > 0}


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _fmt(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def decline(values: list[float], minimum: int) -> tuple[float, float, int] | None:
    """Earlier average, recent average and the size of the recent group, if there is enough data.

    The values are in date order. The most recent half (at least one) is compared with everything before it.
    """
    if len(values) < max(2, minimum):
        return None
    recent_count = max(1, len(values) // 2)
    earlier, recent = values[:-recent_count], values[-recent_count:]
    return _mean(earlier), _mean(recent), recent_count  # type: ignore[return-value]


def evaluate(
    work: list[Work], results: list[Result], attendance: list[Attendance], settings: Settings, now: datetime
) -> Evaluation:
    s = settings
    indicators: list[Indicator] = []
    today = now.date()

    # ------------------------------------------------------------ assignments
    missing = sum(1 for w in work if w.missing(now))
    late = sum(1 for w in work if w.is_late)
    marked = sorted((w for w in work if w.percentage is not None), key=lambda w: w.due_at)
    marks = [w.percentage for w in marked]  # type: ignore[misc]
    assignment_avg = _mean(marks)  # type: ignore[arg-type]

    if missing >= s.missing_assignments_severe:
        indicators.append(Indicator("missing_assignments", "assignments", 3,
            f"{_plural(missing, 'assignment')} missing: not submitted by the deadline "
            f"(serious level: {s.missing_assignments_severe} or more)."))
    elif missing >= s.missing_assignments:
        indicators.append(Indicator("missing_assignments", "assignments", 2,
            f"{_plural(missing, 'assignment')} missing: not submitted by the deadline "
            f"(threshold: {s.missing_assignments} or more)."))
    if late >= s.late_submissions:
        indicators.append(Indicator("repeated_late", "assignments", 1,
            f"{_plural(late, 'late submission')} (threshold: {s.late_submissions} or more)."))
    if len(marks) >= s.min_results and assignment_avg is not None and assignment_avg < s.assignment_benchmark:
        indicators.append(Indicator("low_assignment_average", "assignments", 2,
            f"Assignment average is {_fmt(assignment_avg)}%, below the {_fmt(s.assignment_benchmark)}% benchmark "
            f"({_plural(len(marks), 'marked assignment')})."))
    trend = decline(marks, s.min_results + 1)  # type: ignore[arg-type]
    if trend and trend[0] - trend[1] >= s.decline_points:
        indicators.append(Indicator("declining_assignments", "assignments", 1,
            f"Assignment marks fell from an average of {_fmt(trend[0])}% to {_fmt(trend[1])}% "
            f"in the latest {_plural(trend[2], 'assignment')}."))

    # ------------------------------------------------------------ attendance
    present = sum(1 for a in attendance if a.status == "present")
    absent = sum(1 for a in attendance if a.status == "absent")
    counted = present + absent
    attendance_pct = present / counted * 100 if counted else None
    since = today - timedelta(days=s.recent_days)
    recent = [a for a in attendance if a.day > since]
    earlier = [a for a in attendance if a.day <= since]
    recent_absences = sum(1 for a in recent if a.status == "absent")

    if counted >= s.min_attendance_sessions and attendance_pct is not None and attendance_pct < s.attendance_threshold:
        severe = attendance_pct < s.attendance_severe
        indicators.append(Indicator("low_attendance", "attendance", 3 if severe else 2,
            f"Attendance is {_fmt(attendance_pct)}%, below the configured threshold of {_fmt(s.attendance_threshold)}%"
            + (f" and the serious level of {_fmt(s.attendance_severe)}%" if severe else "")
            + f" ({present} present, {absent} absent; leave not counted)."))
    if recent_absences >= s.repeated_absences:
        indicators.append(Indicator("repeated_absences", "attendance", 1,
            f"{_plural(recent_absences, 'absence')} in the last {s.recent_days} days (threshold: {s.repeated_absences} or more)."))

    def pct(records: list[Attendance]) -> tuple[float | None, int]:
        p = sum(1 for a in records if a.status == "present")
        c = p + sum(1 for a in records if a.status == "absent")
        return (p / c * 100 if c else None), c

    recent_pct, recent_n = pct(recent)
    earlier_pct, earlier_n = pct(earlier)
    if (recent_pct is not None and earlier_pct is not None and min(recent_n, earlier_n) >= 3
            and earlier_pct - recent_pct >= s.decline_points):
        indicators.append(Indicator("declining_attendance", "attendance", 1,
            f"Attendance dropped from {_fmt(earlier_pct)}% to {_fmt(recent_pct)}% in the last {s.recent_days} days."))

    # ------------------------------------------------------------ examinations
    taken = sorted((r for r in results if r.percentage is not None), key=lambda r: r.exam_date)
    scores = [r.percentage for r in taken]
    exam_avg = _mean(scores)  # type: ignore[arg-type]
    poor = sum(1 for v in scores if v < s.exam_benchmark)  # type: ignore[operator]
    if len(scores) >= s.min_results and exam_avg is not None and exam_avg < s.exam_benchmark:
        indicators.append(Indicator("low_exam_average", "exams", 2,
            f"Examination average is {_fmt(exam_avg)}%, below the academic benchmark of {_fmt(s.exam_benchmark)}% "
            f"({_plural(len(scores), 'result')})."))
    if poor >= s.min_results:
        indicators.append(Indicator("repeated_poor_results", "exams", 1,
            f"{poor} of {_plural(len(scores), 'examination result')} are below {_fmt(s.exam_benchmark)}%."))
    trend = decline(scores, s.min_results)  # type: ignore[arg-type]
    if trend and trend[0] - trend[1] >= s.decline_points:
        indicators.append(Indicator("declining_exams", "exams", 1,
            f"Examination scores fell from an average of {_fmt(trend[0])}% to {_fmt(trend[1])}% "
            f"in the latest {_plural(trend[2], 'examination')}."))

    score = sum(i.points for i in indicators)
    areas = {i.area for i in indicators if i.points > 0}
    if score >= s.support_recommended_score and len(areas) >= s.support_min_areas:
        category = "support_recommended"
    elif score >= s.needs_attention_score:
        category = "needs_attention"
    else:
        category = "on_track"

    def r1(value: float | None) -> float | None:
        return None if value is None else round(value, 1)

    metrics = {
        "assignment_average": r1(assignment_avg),
        "marked_assignments": len(marks),
        "missing_assignments": missing,
        "late_submissions": late,
        "total_assignments": len(work),
        "attendance_percentage": r1(attendance_pct),
        "present": present,
        "absent": absent,
        "recent_absences": recent_absences,
        "exam_average": r1(exam_avg),
        "exams_taken": len(scores),
    }
    return Evaluation(category=category, score=score, indicators=indicators, metrics=metrics)


def suggestions(category: str, indicators: list[dict]) -> list[str]:
    if category == "on_track":
        return [SUGGESTED_ACTIONS["on_track"]]
    areas = []
    for i in indicators:
        if i["area"] not in areas:
            areas.append(i["area"])
    return [SUGGESTED_ACTIONS[category]] + [AREA_SUGGESTIONS[a] for a in areas]


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

PAIRS = """
pairs as (
  select e.student_id, e.course_id
  from public.enrollments e
  where e.status = 'active' and e.student_id = any(%(ids)s::uuid[])
)
"""


def load_settings(conn: Connection) -> Settings:
    row = conn.execute("select * from public.warning_settings where id").fetchone()
    return Settings.from_row(row) if row else Settings()


def refresh(conn: Connection, student_ids: list[UUID] | None = None, now: datetime | None = None) -> int:
    """Re-evaluate students (all when None) and record any change in the history. Returns how many changed.

    `conn` must be a Database.system() connection: the engine needs every course a student takes.
    """
    now = now or datetime.now(timezone.utc)
    conn.execute("select pg_advisory_xact_lock(3604)")  # one evaluation at a time keeps the history consistent
    if student_ids is None:
        student_ids = [r["id"] for r in conn.execute("select id from public.students").fetchall()]
    if not student_ids:
        return 0
    settings = load_settings(conn)
    facts = _load_facts(conn, PAIRS, {"ids": list(student_ids)})
    work: dict[UUID, list[Work]] = defaultdict(list)
    results: dict[UUID, list[Result]] = defaultdict(list)
    att: dict[UUID, list[Attendance]] = defaultdict(list)
    for w in facts.work:
        work[w.student_id].append(w)
    for r in facts.results:
        results[r.student_id].append(r)
    for a in facts.attendance:
        att[a.student_id].append(a)

    current = {
        r["student_id"]: r
        for r in conn.execute(
            "select student_id, category::text as category, indicators from public.student_warnings"
            " where student_id = any(%s::uuid[])",
            (list(student_ids),),
        ).fetchall()
    }
    changed = 0
    for sid in student_ids:
        ev = evaluate(work[sid], results[sid], att[sid], settings, now)
        indicators = [asdict(i) for i in ev.indicators]
        before = current.get(sid)
        signature = (ev.category, sorted(i.code for i in ev.indicators))
        if before is not None and (before["category"], sorted(i["code"] for i in before["indicators"])) == signature:
            conn.execute(
                "update public.student_warnings set score = %s, indicators = %s, metrics = %s, evaluated_at = %s"
                " where student_id = %s",
                (ev.score, Jsonb(indicators), Jsonb(ev.metrics), now, sid),
            )
            continue
        changed += 1
        conn.execute(
            """
            insert into public.student_warnings
              (student_id, category, score, indicators, metrics, evaluated_at, changed_at, acknowledged_at, acknowledged_by)
            values (%(sid)s, %(cat)s, %(score)s, %(ind)s, %(metrics)s, %(now)s, %(now)s, null, null)
            on conflict (student_id) do update set
              category = excluded.category, score = excluded.score, indicators = excluded.indicators,
              metrics = excluded.metrics, evaluated_at = excluded.evaluated_at, changed_at = excluded.changed_at,
              acknowledged_at = null, acknowledged_by = null
            """,
            {"sid": sid, "cat": ev.category, "score": ev.score, "ind": Jsonb(indicators), "metrics": Jsonb(ev.metrics), "now": now},
        )
        conn.execute(
            "insert into public.warning_history (student_id, category, previous_category, score, indicators, created_at)"
            " values (%s, %s, %s, %s, %s, %s)",
            (sid, ev.category, before["category"] if before else None, ev.score, Jsonb(indicators), now),
        )
    conn.execute("delete from public.warning_refresh_queue where student_id = any(%s::uuid[])", (list(student_ids),))
    return changed


def refresh_queued(conn: Connection) -> int:
    """Evaluate the students whose records changed since their last evaluation."""
    ids = [r["student_id"] for r in conn.execute("select student_id from public.warning_refresh_queue").fetchall()]
    return refresh(conn, ids) if ids else 0



# ---------------------------------------------------------------------------
# The student's own, gentle view: no category label, no score, no staff notes.
# ---------------------------------------------------------------------------

STUDENT_TIPS = {
    "attendance": "Regular attendance makes it much easier to keep up. If something is making it hard to attend, "
                  "let a teacher know; they can help you catch up.",
    "assignments": "Talk to your teacher about any work you have missed; they can help you plan how to catch up.",
    "exams": "Ask your teacher which topics to revisit, and use revision sessions or study groups if they are available.",
}


def student_focus(indicators: list[dict], metrics: dict, settings: Settings) -> list[dict]:
    """Plain, encouraging wording for each indicator, one line per rule that fired."""
    m, s = metrics, settings

    def pct(value) -> str:
        return "—" if value is None else f"{_fmt(value)}%"

    texts = {
        "missing_assignments": f"{_plural(m.get('missing_assignments', 0), 'assignment')} past the deadline "
                               "not submitted yet.",
        "repeated_late": f"{_plural(m.get('late_submissions', 0), 'submission')} handed in after the deadline.",
        "low_assignment_average": f"Your assignment average is {pct(m.get('assignment_average'))}. "
                                  "Feedback on recent work can show you what to focus on.",
        "declining_assignments": "Your recent assignment marks are lower than your earlier ones.",
        "low_attendance": f"Your attendance is {pct(m.get('attendance_percentage'))}. "
                          f"Aim for at least {_fmt(s.attendance_threshold)}%.",
        "repeated_absences": f"You missed {_plural(m.get('recent_absences', 0), 'class session')} in the last {s.recent_days} days.",
        "declining_attendance": "Your attendance has dropped recently.",
        "low_exam_average": f"Your examination average is {pct(m.get('exam_average'))}.",
        "repeated_poor_results": "Several examination results were below where you would want them.",
        "declining_exams": "Your recent examination results are lower than your earlier ones.",
    }
    return [{"area": i["area"], "text": texts[i["code"]]} for i in indicators if i["code"] in texts]


def student_check_in(category: str, indicators: list[dict], metrics: dict, settings: Settings) -> dict:
    if category == "on_track":
        return {
            "status": "on_track",
            "headline": "You're on track",
            "message": "Your attendance, assignments and examinations all look steady. Keep it up!",
            "focus": [],
            "tips": [],
        }
    areas: list[str] = []
    for i in indicators:
        if i["area"] not in areas:
            areas.append(i["area"])
    return {
        "status": "check_in",
        "headline": "A few things to look at",
        "message": "Here is where some extra attention could help. This is not a mark against you: your teachers "
                   "use the same information to offer support, and you can always ask them for help.",
        "focus": student_focus(indicators, metrics, settings),
        "tips": [STUDENT_TIPS[a] for a in areas],
    }
