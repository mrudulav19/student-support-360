"""Milestone 3: dashboard analytics.

A fresh term and course with a known set of records, so every dashboard number
can be checked against a hand calculation and against the database itself.
"""

import uuid
from datetime import UTC, date, datetime, timedelta

import psycopg
import pytest

from app.analytics import (
    Attendance,
    Result,
    Work,
    attendance_trend,
    overall_performance,
    performance_band,
    progress,
    summarise,
)

NOW = datetime.now(UTC)
TODAY = date.today()


def ago(days: int) -> str:
    return (NOW - timedelta(days=days)).isoformat()


@pytest.fixture(scope="module")
def scenario(client, seed, db_url):
    from tests.conftest import make_token, new_session

    def hdr(name):
        uid = seed[name]["id"]
        return {"Authorization": f"Bearer {make_token(uid, session_id=new_session(db_url, uid))}"}

    admin, teacher = hdr("admin"), hdr("teacher1")
    tag = uuid.uuid4().hex[:6].upper()
    term = client.post("/api/terms", json={"name": f"M3 Term {tag}", "start_date": str(TODAY - timedelta(days=60)),
                                           "end_date": str(TODAY + timedelta(days=60)), "status": "active"}, headers=admin)
    assert term.status_code == 201, term.text
    term_id = term.json()["id"]
    course = client.post("/api/courses", json={
        "code": f"M3-{tag}", "title": "Analytics Test Course", "department": "Computer Science", "semester": 3,
        "credits": 4, "teacher_id": str(seed["teacher1"]["teacher_id"]), "term_id": term_id}, headers=admin)
    assert course.status_code == 201, course.text
    cid = course.json()["id"]
    record_only = client.post("/api/students", json={
        "full_name": f"Robin Vale {tag}", "email": f"robin.{tag.lower()}@example.com", "program": "B.Tech",
        "department": "Computer Science", "semester": 3, "enrollment_year": 2025, "account_status": "active"},
        headers=admin)
    assert record_only.status_code == 201, record_only.text
    s1, s2, r = str(seed["student1"]["student_id"]), str(seed["student2"]["student_id"]), record_only.json()["id"]
    assert client.post(f"/api/courses/{cid}/enrollments", json={"student_ids": [s1, s2, r]}, headers=admin).status_code == 200

    def assignment(title, max_marks, due):
        res = client.post(f"/api/courses/{cid}/assignments", json={"title": title, "max_marks": max_marks, "due_at": due},
                          headers=teacher)
        assert res.status_code == 201, res.text
        return res.json()["id"]

    def submit(aid, sid, **body):
        res = client.put(f"/api/assignments/{aid}/submissions/{sid}", json=body, headers=teacher)
        assert res.status_code == 200, res.text

    a1 = assignment("Arrays", 20, ago(10))
    a2 = assignment("Recursion", 10, ago(3))
    assignment("Graphs", 20, (NOW + timedelta(days=5)).isoformat())
    submit(a1, s1, status="graded", marks_obtained=15, submitted_at=ago(11))   # 75%
    submit(a1, s2, status="graded", marks_obtained=8, submitted_at=ago(9))     # 40%, late
    submit(a2, s1, status="submitted", submitted_at=ago(4))                    # not marked yet

    days = [TODAY - timedelta(days=d) for d in (9, 8, 2, 1)]
    marks = {s1: "PPPL", s2: "PAAP", r: "AAAP"}
    names = {"P": "present", "A": "absent", "L": "leave"}
    for i, day in enumerate(days):
        res = client.put(f"/api/courses/{cid}/attendance", headers=teacher, json={
            "date": str(day), "records": [{"student_id": sid, "status": names[m[i]]} for sid, m in marks.items()]})
        assert res.status_code == 200, res.text

    def exam(name, max_marks, day, results):
        res = client.post(f"/api/courses/{cid}/exams", json={"name": name, "max_marks": max_marks, "exam_date": str(day)},
                          headers=teacher)
        assert res.status_code == 201, res.text
        for sid, value in results.items():
            put = client.put(f"/api/exams/{res.json()['id']}/results/{sid}", json={"marks_obtained": value}, headers=teacher)
            assert put.status_code == 200, put.text

    exam("Unit Test", 50, TODAY - timedelta(days=7), {s1: 40, s2: 20, r: 15})   # 80%, 40%, 30%
    exam("Mid-term", 100, TODAY - timedelta(days=1), {s1: 90, s2: 30})          # 90%, 30%
    return {"term": term_id, "course": cid, "s1": s1, "s2": s2, "r": r, "a2": a2, "code": f"M3-{tag}"}


def test_student_dashboard_values_match_hand_calculation(client, auth_header, scenario):
    res = client.get(f"/api/analytics/me?course_id={scenario['course']}", headers=auth_header("student1"))
    assert res.status_code == 200, res.text
    body = res.json()
    s = body["summary"]
    assert (s["total_assignments"], s["submitted_assignments"], s["missing_assignments"], s["late_submissions"]) == (3, 2, 0, 0)
    assert s["assignment_average"] == 75.0
    assert (s["present"], s["absent"], s["leave"], s["attendance_percentage"]) == (3, 0, 1, 100.0)
    assert (s["exams_taken"], s["exam_average"]) == (2, 85.0)
    assert body["overall_performance"] == 84.0 and body["performance_band"] == "good"
    assert [u["title"] for u in body["upcoming"]] == ["Graphs"]
    assert [(p["title"], p["percentage"]) for p in body["assignment_chart"]] == [("Arrays", 75.0), ("Recursion", None)]
    assert [(p["name"], p["percentage"]) for p in body["exam_chart"]] == [("Unit Test", 80.0), ("Mid-term", 90.0)]
    assert sum(w["present"] for w in body["attendance_trend"]) == 3
    assert body["progress"][-1]["overall"] == 84.0
    assert body["recent_activity"] and not any("Robin" in a["text"] for a in body["recent_activity"])
    assert {c["code"] for c in body["filters"]["courses"]} >= {scenario["code"]}


def test_missing_and_late_are_counted_correctly(client, auth_header, scenario, db_url):
    res = client.get(f"/api/analytics/students/{scenario['s2']}?course_id={scenario['course']}", headers=auth_header("teacher1"))
    assert res.status_code == 200, res.text
    s = res.json()["summary"]
    assert (s["submitted_assignments"], s["missing_assignments"], s["late_submissions"]) == (1, 1, 1)
    assert s["attendance_percentage"] == 50.0 and s["exam_average"] == 35.0
    assert res.json()["overall_performance"] == 40.0 and res.json()["performance_band"] == "needs_improvement"
    statuses = {p["title"]: p["status"] for p in res.json()["assignment_chart"]}
    assert statuses == {"Arrays": "graded", "Recursion": "missing"}

    # Cross-check against the database directly.
    with psycopg.connect(db_url) as conn:
        missing = conn.execute(
            """select count(*) from public.assignments a
               left join public.assignment_submissions s on s.assignment_id = a.id and s.student_id = %s
               where a.course_id = %s and a.due_at < now() and coalesce(s.status, 'not_submitted') = 'not_submitted'""",
            (scenario["s2"], scenario["course"]),
        ).fetchone()[0]
    assert missing == s["missing_assignments"]


def test_teacher_dashboard_values(client, auth_header, scenario):
    res = client.get(f"/api/analytics/teaching?course_id={scenario['course']}", headers=auth_header("teacher1"))
    assert res.status_code == 200, res.text
    body = res.json()
    st = body["stats"]
    assert st["total_students"] == 3
    assert st["assignment_average"] == 57.5
    assert st["attendance_average"] == 54.5          # 6 present / 11 present+absent
    assert st["exam_average"] == 54.0
    assert (st["missing_assignments"], st["students_with_missing"], st["late_submissions"]) == (3, 2, 1)
    assert st["submission_rate"] == 50.0

    # "Requiring attention" comes from the early-warning engine, which looks at each student's whole record.
    by_id = {s["student_id"]: s for s in body["students"]}
    assert all(s["warning_category"] is not None for s in body["students"])
    flagged = [s for s in body["students"] if s["warning_category"] != "on_track"]
    assert st["students_requiring_attention"] == len(flagged)
    assert by_id[scenario["s2"]]["warning_category"] != "on_track" and by_id[scenario["s2"]]["reasons"]
    robin = by_id[scenario["r"]]
    assert robin["missing_assignments"] == 2 and robin["overall_performance"] == 28.3
    assert any("missing" in reason for reason in robin["reasons"])

    assert {m["title"]: (m["missing"], m["expected"]) for m in body["missing_by_assignment"]} == {"Arrays": (1, 3), "Recursion": (2, 3)}
    exams = {e["name"]: e for e in body["exam_chart"]}
    assert (exams["Unit Test"]["average"], exams["Unit Test"]["highest"], exams["Unit Test"]["lowest"]) == (50.0, 80.0, 30.0)
    assert (exams["Mid-term"]["results_entered"], exams["Mid-term"]["expected"]) == (2, 3)
    assert [p["title"] for p in body["assignment_chart"]] == ["Arrays", "Recursion"]
    assert any(a["text"].startswith("Robin Vale") for a in body["recent_activity"])  # names the student

    by_term = client.get(f"/api/analytics/teaching?term_id={scenario['term']}", headers=auth_header("teacher1")).json()
    assert by_term["stats"] == st
    admin = client.get(f"/api/analytics/teaching?course_id={scenario['course']}", headers=auth_header("admin")).json()
    assert admin["stats"] == st


def test_dashboard_matches_profile_summary(client, auth_header, seed):
    sid = seed["student1"]["student_id"]
    dashboard = client.get("/api/analytics/me", headers=auth_header("student1")).json()["summary"]
    profile = client.get(f"/api/students/{sid}", headers=auth_header("student1")).json()["summary"]
    assert dashboard == profile


def test_charts_update_when_records_change(client, auth_header, scenario):
    url = f"/api/analytics/students/{scenario['s2']}?course_id={scenario['course']}"
    before = client.get(url, headers=auth_header("teacher1")).json()
    res = client.put(f"/api/assignments/{scenario['a2']}/submissions/{scenario['s2']}",
                     json={"status": "graded", "marks_obtained": 10, "submitted_at": ago(1)}, headers=auth_header("teacher1"))
    assert res.status_code == 200, res.text
    after = client.get(url, headers=auth_header("teacher1")).json()
    assert before["summary"]["missing_assignments"] == 1 and after["summary"]["missing_assignments"] == 0
    assert after["summary"]["late_submissions"] == 2 and after["summary"]["assignment_average"] == 70.0
    assert {p["title"]: p["percentage"] for p in after["assignment_chart"]}["Recursion"] == 100.0
    assert after["progress"][-1]["assignment_average"] == 70.0
    teaching = client.get(f"/api/analytics/teaching?course_id={scenario['course']}", headers=auth_header("teacher1")).json()
    assert teaching["stats"]["missing_assignments"] == 2


def test_students_cannot_view_another_students_dashboard(client, auth_header, scenario):
    assert client.get(f"/api/analytics/students/{scenario['s1']}", headers=auth_header("student2")).status_code == 403
    assert client.get("/api/analytics/teaching", headers=auth_header("student1")).status_code == 403
    mine = client.get("/api/analytics/me", headers=auth_header("student2")).json()
    other = client.get(f"/api/analytics/students/{scenario['s1']}", headers=auth_header("admin")).json()
    assert mine["summary"] != other["summary"]
    # A course the student is not enrolled in is not found, rather than leaking its data.
    assert client.get(f"/api/analytics/me?course_id={scenario['course']}", headers=auth_header("student3")).status_code == 404


def test_teachers_only_see_their_own_courses(client, auth_header, scenario, seed):
    assert client.get(f"/api/analytics/teaching?course_id={scenario['course']}", headers=auth_header("teacher2")).status_code == 404
    assert client.get(f"/api/analytics/students/{scenario['r']}", headers=auth_header("teacher2")).status_code == 404
    mine = client.get("/api/analytics/teaching", headers=auth_header("teacher1")).json()
    assert all("MA102" not in s["course_codes"] for s in mine["students"])
    assert str(seed["student3"]["student_id"]) not in {s["student_id"] for s in mine["students"]}


def test_unknown_filters_are_rejected(client, auth_header):
    missing = uuid.uuid4()
    assert client.get(f"/api/analytics/me?term_id={missing}", headers=auth_header("student1")).status_code == 404
    assert client.get(f"/api/analytics/teaching?course_id={missing}", headers=auth_header("teacher1")).status_code == 404
    assert client.get("/api/analytics/teaching?course_id=not-a-uuid", headers=auth_header("teacher1")).status_code == 422


def test_empty_dashboards(client, auth_header):
    """A teacher with no matching records gets zeros and empty lists, not errors."""
    missing_term = client.post("/api/terms", json={"name": f"Empty {uuid.uuid4().hex[:6]}", "start_date": "2030-01-01",
                                                   "end_date": "2030-06-30"}, headers=auth_header("admin")).json()["id"]
    body = client.get(f"/api/analytics/teaching?term_id={missing_term}", headers=auth_header("teacher1")).json()
    assert body["stats"]["total_students"] == 0 and body["stats"]["assignment_average"] is None
    assert body["students"] == [] and body["progress"] == [] and body["recent_activity"] == []
    me = client.get(f"/api/analytics/me?term_id={missing_term}", headers=auth_header("student1")).json()
    assert me["summary"]["total_assignments"] == 0 and me["overall_performance"] is None and me["performance_band"] is None


# ------------------------------------------------------------------ pure calculations
def test_overall_performance_weights_and_missing_parts():
    assert overall_performance(80, 60, 100) == 76.0
    assert overall_performance(None, 30, 25) == 28.3        # re-weighted over the parts with data
    assert overall_performance(None, None, None) is None
    assert performance_band(75) == "good" and performance_band(74.9) == "satisfactory"
    assert performance_band(50) == "satisfactory" and performance_band(49.9) == "needs_improvement"


def test_attendance_trend_and_progress_are_weekly_and_cumulative():
    sid, eid, aid = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    monday = date(2026, 11, 2)
    att = [Attendance(sid, monday, "present", "X"), Attendance(sid, monday + timedelta(days=1), "absent", "X"),
           Attendance(sid, monday + timedelta(days=7), "present", "X"), Attendance(sid, monday + timedelta(days=8), "leave", "X")]
    trend = attendance_trend(att)
    assert [(t.week_start, t.percentage) for t in trend] == [(monday, 50.0), (monday + timedelta(days=7), 100.0)]

    due = datetime(2026, 11, 3, 17, tzinfo=UTC)
    work = [Work(sid, aid, "A", "X", 20, due, "graded", due, 10, False)]
    results = [Result(sid, eid, "E", "X", 50, monday + timedelta(days=9), 40)]
    points = progress(work, results, att, monday + timedelta(days=10))
    assert [p.assignment_average for p in points] == [50.0, 50.0]
    assert [p.exam_average for p in points] == [None, 80.0]
    assert [p.attendance_percentage for p in points] == [50.0, 66.7]   # cumulative: 2 present of 3


def test_summary_rules_leave_and_unsubmitted_future_work():
    sid = uuid.uuid4()
    now = datetime(2026, 11, 10, tzinfo=UTC)
    work = [
        Work(sid, uuid.uuid4(), "past", "X", 10, now - timedelta(days=1), "not_submitted", None, None, False),
        Work(sid, uuid.uuid4(), "future", "X", 10, now + timedelta(days=1), "not_submitted", None, None, False),
        Work(sid, uuid.uuid4(), "late", "X", 10, now - timedelta(days=2), "late", now, None, True),
    ]
    att = [Attendance(sid, date(2026, 11, 2), "leave", "X"), Attendance(sid, date(2026, 11, 3), "present", "X")]
    s = summarise(work, [], att, now)
    assert (s.total_assignments, s.submitted_assignments, s.missing_assignments, s.late_submissions) == (3, 1, 1, 1)
    assert s.attendance_percentage == 100.0 and s.assignment_average is None
