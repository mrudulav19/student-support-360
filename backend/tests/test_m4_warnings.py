"""Milestone 4: early warning engine, warning history and interventions."""

import json
import uuid
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import psycopg
import pytest

from app.analytics import Attendance, Result, Work
from app.warnings import Settings, evaluate

NOW = datetime(2026, 12, 21, 12, tzinfo=UTC)
TODAY = NOW.date()
SID = uuid.uuid4()
DEFAULTS = Settings()


# ------------------------------------------------------------------ engine (pure rules)
def work(n: int, *, missing: int = 0, late: int = 0, pct: float = 80.0, start_days: int = 40) -> list[Work]:
    """n past-due assignments out of 20 marks: the first `missing` not submitted, the next `late` late."""
    items = []
    for i in range(n):
        due = NOW - timedelta(days=start_days - i * 3)
        if i < missing:
            items.append(Work(SID, uuid.uuid4(), f"A{i}", "X", 20, due, "not_submitted", None, None, False))
        else:
            is_late = i < missing + late
            items.append(Work(SID, uuid.uuid4(), f"A{i}", "X", 20, due, "graded", due, pct / 5, is_late))
    return items


def attendance(present: int, absent: int, *, days_back: int = 40) -> list[Attendance]:
    statuses = ["present"] * present + ["absent"] * absent
    return [Attendance(SID, TODAY - timedelta(days=days_back - i), s, "X") for i, s in enumerate(statuses)]


def exams(*percentages: float) -> list[Result]:
    return [Result(SID, uuid.uuid4(), f"E{i}", "X", 100, TODAY - timedelta(days=30 - i * 7), p)
            for i, p in enumerate(percentages)]


def codes(ev) -> set[str]:
    return {i.code for i in ev.indicators}


def test_healthy_student_is_on_track():
    ev = evaluate(work(5, pct=82), exams(78, 81), attendance(18, 1), DEFAULTS, NOW)
    assert ev.category == "on_track" and ev.score == 0 and ev.indicators == []


def test_one_missing_assignment_does_not_trigger_a_warning():
    ev = evaluate(work(5, missing=1, pct=75), exams(70, 72), attendance(18, 2), DEFAULTS, NOW)
    assert ev.category == "on_track"
    assert "missing_assignments" not in codes(ev)


def test_multiple_missing_assignments_generate_an_appropriate_warning():
    two = evaluate(work(6, missing=2, pct=75), exams(70, 72), attendance(18, 2), DEFAULTS, NOW)
    assert two.category == "needs_attention" and "missing_assignments" in codes(two)
    assert any("2 assignments missing" in i.reason for i in two.indicators)
    four = evaluate(work(6, missing=4, pct=75), exams(70, 72), attendance(18, 2), DEFAULTS, NOW)
    # More missing work scores higher, but one area alone never reaches Support Recommended.
    assert four.score > two.score and four.category == "needs_attention"


def test_low_attendance_triggers_an_attendance_warning():
    ev = evaluate(work(4, pct=80), exams(75, 77), attendance(13, 7), DEFAULTS, NOW)
    low = next(i for i in ev.indicators if i.code == "low_attendance")
    assert low.area == "attendance" and "65%" in low.reason and "75%" in low.reason
    assert ev.category == "needs_attention"


def test_declining_examination_performance_is_detected():
    ev = evaluate(work(4, pct=80), exams(82, 80, 64, 60), attendance(18, 1), DEFAULTS, NOW)
    decline = next(i for i in ev.indicators if i.code == "declining_exams")
    assert "81%" in decline.reason and "62%" in decline.reason
    assert "low_exam_average" not in codes(ev)  # still above the benchmark


def test_one_isolated_low_score_is_not_a_warning():
    ev = evaluate(work(4, pct=80), exams(22), attendance(18, 1), DEFAULTS, NOW)
    assert ev.category == "on_track" and ev.indicators == []


def test_multiple_persistent_indicators_produce_support_recommended():
    """The Alex Morgan example from the brief."""
    ev = evaluate(work(9, missing=4, pct=55), exams(46, 50), attendance(31, 19), DEFAULTS, NOW)
    assert (ev.metrics["attendance_percentage"], ev.metrics["assignment_average"], ev.metrics["missing_assignments"]) == (62.0, 55.0, 4)
    assert ev.metrics["exam_average"] == 48.0
    assert ev.category == "support_recommended"
    assert {"low_attendance", "missing_assignments", "low_exam_average"} <= codes(ev)
    assert {i.area for i in ev.indicators} == {"attendance", "assignments", "exams"}


def test_thresholds_are_configurable():
    student = (work(4, pct=80), exams(75, 77), attendance(16, 4))  # 80% attendance
    assert evaluate(*student, DEFAULTS, NOW).category == "on_track"
    strict = replace(DEFAULTS, attendance_threshold=85)
    assert evaluate(*student, strict, NOW).category == "needs_attention"


def test_repeated_absences_and_late_work_add_points():
    recent_absences = attendance(10, 0) + [Attendance(SID, TODAY - timedelta(days=d), "absent", "X") for d in (1, 3, 5)]
    ev = evaluate(work(5, late=3, pct=70), exams(70, 70), recent_absences, DEFAULTS, NOW)
    assert {"repeated_absences", "repeated_late", "declining_attendance"} <= codes(ev)


# ------------------------------------------------------------------ API, database and history
@contextmanager
def as_user(db_url: str, user_id):
    with psycopg.connect(db_url) as conn:
        with conn.transaction():
            conn.execute("select set_config('request.jwt.claims', %s, true)", (json.dumps({"sub": str(user_id)}),))
            conn.execute("set local role authenticated")
            yield conn


@pytest.fixture(scope="module")
def m4(client, seed, db_url):
    """A course taught by teacher1 with two fresh record-only students (no other records anywhere)."""
    from tests.conftest import make_token, new_session

    def hdr(name):
        uid = seed[name]["id"]
        return {"Authorization": f"Bearer {make_token(uid, session_id=new_session(db_url, uid))}"}

    admin = hdr("admin")
    tag = uuid.uuid4().hex[:6]
    course = client.post("/api/courses", headers=admin, json={
        "code": f"M4-{tag}".upper(), "title": "Warning Test Course", "teacher_id": str(seed["teacher1"]["teacher_id"])})
    assert course.status_code == 201, course.text
    ids = {}
    for key in ("healthy", "struggling"):
        res = client.post("/api/students", headers=admin, json={
            "full_name": f"{key.title()} Student {tag}", "email": f"m4.{key}.{tag}@example.com", "department": "Computer Science",
            "semester": 3, "enrollment_year": 2025, "account_status": "active"})
        assert res.status_code == 201, res.text
        ids[key] = res.json()["id"]
    res = client.post(f"/api/courses/{course.json()['id']}/enrollments", headers=admin, json={"student_ids": list(ids.values())})
    assert res.status_code == 200, res.text
    return {"course": course.json()["id"], **ids}


def record(client, auth_header, m4, student_key, *, attendance_marks=None, exam_marks=None):
    teacher = auth_header("teacher1")
    sid = m4[student_key]
    for i, status in enumerate(attendance_marks or []):
        day = date.today() - timedelta(days=30 - i)
        res = client.put(f"/api/courses/{m4['course']}/attendance", headers=teacher,
                         json={"date": str(day), "records": [{"student_id": sid, "status": status}]})
        assert res.status_code == 200, res.text
    for i, marks in enumerate(exam_marks or []):
        exam = client.post(f"/api/courses/{m4['course']}/exams", headers=teacher, json={
            "name": f"Exam {uuid.uuid4().hex[:4]}", "max_marks": 100, "exam_date": str(date.today() - timedelta(days=20 - i))})
        assert exam.status_code == 201, exam.text
        res = client.put(f"/api/exams/{exam.json()['id']}/results/{sid}", headers=teacher, json={"marks_obtained": marks})
        assert res.status_code == 200, res.text


def stored(db_url, sid):
    with psycopg.connect(db_url) as conn:
        row = conn.execute("select category::text, acknowledged_at from public.student_warnings where student_id = %s",
                           (sid,)).fetchone()
        history = conn.execute("select count(*) from public.warning_history where student_id = %s", (sid,)).fetchone()[0]
    return row, history


def test_new_students_start_on_track(client, auth_header, m4):
    res = client.get(f"/api/warnings/students/{m4['healthy']}", headers=auth_header("teacher1"))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["category"] == "on_track" and body["indicators"] == [] and len(body["history"]) == 1
    assert body["suggested_actions"] == ["No action needed. Keep encouraging the student."]


def test_updating_records_recalculates_the_warning(client, auth_header, m4, db_url):
    sid = m4["struggling"]
    client.get(f"/api/warnings/students/{sid}", headers=auth_header("teacher1"))  # first evaluation
    # Low attendance alone: the write itself triggers re-evaluation, no page view needed.
    record(client, auth_header, m4, "struggling", attendance_marks=["present", "absent"] * 4 + ["absent"] * 2)
    (category, _), history = stored(db_url, sid)
    assert category == "needs_attention" and history >= 2

    # Two past-due assignments never submitted, and two poor exams: now several areas.
    teacher = auth_header("teacher1")
    for days in (10, 5):
        res = client.post(f"/api/courses/{m4['course']}/assignments", headers=teacher, json={
            "title": f"Task {days}", "max_marks": 10, "due_at": (datetime.now(UTC) - timedelta(days=days)).isoformat()})
        assert res.status_code == 201
    record(client, auth_header, m4, "struggling", exam_marks=[42, 35])
    detail = client.get(f"/api/warnings/students/{sid}", headers=teacher).json()
    assert detail["category"] == "support_recommended"
    assert {i["code"] for i in detail["indicators"]} >= {"low_attendance", "missing_assignments", "low_exam_average"}
    assert detail["suggested_actions"][0].startswith("Arrange a supportive conversation")
    cats = [h["category"] for h in detail["history"]]
    assert cats[0] == "support_recommended" and "needs_attention" in cats and cats[-1] == "on_track"
    assert detail["history"][0]["previous_category"] is not None

    # The healthy student in the same course got the two missing assignments too.
    healthy = client.get(f"/api/warnings/students/{m4['healthy']}", headers=teacher).json()
    assert healthy["category"] == "needs_attention" and healthy["metrics"]["missing_assignments"] == 2


def test_changes_made_outside_the_api_are_picked_up(client, auth_header, m4, seed, db_url):
    """A teacher writing straight to Supabase (REST) queues the student; the next view re-evaluates."""
    sid = m4["healthy"]
    with as_user(db_url, seed["teacher1"]["id"]) as conn:
        assignments = conn.execute("select id from public.assignments where course_id = %s", (m4["course"],)).fetchall()
        for (aid,) in assignments:
            conn.execute(
                "insert into public.assignment_submissions (assignment_id, student_id, status, submitted_at, marks_obtained)"
                " values (%s, %s, 'graded', now() - interval '20 days', 9)", (aid, sid))
    with psycopg.connect(db_url) as conn:
        assert conn.execute("select 1 from public.warning_refresh_queue where student_id = %s", (sid,)).fetchone()
    body = client.get(f"/api/warnings/students/{sid}", headers=auth_header("teacher1")).json()
    assert body["category"] == "on_track" and body["metrics"]["missing_assignments"] == 0


def test_teachers_acknowledge_warnings_and_changes_reset_it(client, auth_header, m4, db_url):
    sid = m4["struggling"]
    res = client.post(f"/api/warnings/students/{sid}/acknowledge", headers=auth_header("teacher1"))
    assert res.status_code == 200, res.text
    assert res.json()["acknowledged_at"] and res.json()["acknowledged_by_name"]
    assert res.json()["history"][0]["acknowledged_at"] is not None
    assert "repeated_absences" not in {i["code"] for i in res.json()["indicators"]}
    # A new problem (three absences this week) changes the reasons, so it needs acknowledging again.
    for days_ago in (1, 2, 3):
        client.put(f"/api/courses/{m4['course']}/attendance", headers=auth_header("teacher1"), json={
            "date": str(date.today() - timedelta(days=days_ago)), "records": [{"student_id": sid, "status": "absent"}]})
    after = client.get(f"/api/warnings/students/{sid}", headers=auth_header("teacher1")).json()
    assert "repeated_absences" in {i["code"] for i in after["indicators"]}
    assert after["acknowledged_at"] is None and after["history"][1]["acknowledged_at"] is not None
    assert client.post(f"/api/warnings/students/{sid}/acknowledge", headers=auth_header("teacher2")).status_code == 404


def test_warning_list_filters_by_category_and_course(client, auth_header, m4):
    teacher = auth_header("teacher1")
    everyone = client.get("/api/warnings", params={"course_id": m4["course"]}, headers=teacher).json()
    assert {s["student_id"] for s in everyone["students"]} == {m4["healthy"], m4["struggling"]}
    flagged = client.get("/api/warnings", params={"course_id": m4["course"], "category": "support_recommended"}, headers=teacher).json()
    assert [s["student_id"] for s in flagged["students"]] == [m4["struggling"]]
    assert flagged["counts"]["support_recommended"] >= 1
    row = flagged["students"][0]
    assert row["indicators"] and all(i["reason"] for i in row["indicators"])
    assert client.get("/api/warnings", params={"category": "nope"}, headers=teacher).status_code == 422
    assert client.get("/api/warnings", params={"course_id": m4["course"]}, headers=auth_header("teacher2")).status_code == 404


def test_intervention_lifecycle(client, auth_header, m4):
    teacher = auth_header("teacher1")
    sid = m4["struggling"]
    created = client.post(f"/api/students/{sid}/interventions", headers=teacher, json={
        "title": "Supportive conversation about attendance", "note": "Spoke briefly after class; meeting booked."})
    assert created.status_code == 201, created.text
    iid = created.json()["id"]
    assert created.json()["status"] == "pending" and created.json()["notes"][0]["status_change"] == "pending"

    no_date = client.patch(f"/api/interventions/{iid}", headers=teacher, json={"status": "follow_up_scheduled"})
    assert no_date.status_code == 422
    follow_up = str(date.today() + timedelta(days=7))
    scheduled = client.patch(f"/api/interventions/{iid}", headers=teacher,
                             json={"status": "follow_up_scheduled", "follow_up_date": follow_up, "note": "Check progress next week."})
    assert scheduled.status_code == 200 and scheduled.json()["follow_up_date"] == follow_up
    assert scheduled.json()["notes"][-1]["status_change"] == "follow_up_scheduled"

    noted = client.post(f"/api/interventions/{iid}/notes", headers=auth_header("admin"), json={"body": "Tutor arranged."})
    assert noted.status_code == 201 and len(noted.json()["notes"]) == 3

    listed = client.get("/api/warnings", params={"course_id": m4["course"]}, headers=teacher).json()
    summary = next(s for s in listed["students"] if s["student_id"] == sid)["interventions"]
    assert summary == {"open_count": 1, "latest_status": "follow_up_scheduled", "next_follow_up": follow_up}

    resolved = client.patch(f"/api/interventions/{iid}", headers=teacher, json={"status": "resolved"}).json()
    assert resolved["status"] == "resolved" and resolved["resolved_at"]
    open_ids = {i["id"] for i in client.get("/api/interventions", headers=teacher).json()}
    assert iid not in open_ids
    assert iid in {i["id"] for i in client.get("/api/interventions", params={"status": "resolved"}, headers=teacher).json()}
    detail = client.get(f"/api/warnings/students/{sid}", headers=teacher).json()
    assert detail["interventions"][0]["id"] == iid and len(detail["interventions"][0]["notes"]) == 4


def test_students_and_other_teachers_cannot_see_warnings_or_interventions(client, auth_header, m4, seed, db_url):
    sid = m4["struggling"]
    for path in ("/api/warnings", f"/api/warnings/students/{sid}", "/api/interventions", "/api/warnings/settings"):
        assert client.get(path, headers=auth_header("student1")).status_code == 403, path
    assert client.get(f"/api/warnings/students/{sid}", headers=auth_header("teacher2")).status_code == 404
    assert client.post(f"/api/students/{sid}/interventions", headers=auth_header("teacher2"),
                       json={"title": "Not my student"}).status_code == 404
    # Row Level Security, as if calling Supabase directly.
    for who in ("student1", "teacher2"):
        with as_user(db_url, seed[who]["id"]) as conn:
            assert conn.execute("select count(*) from public.student_warnings where student_id = %s", (sid,)).fetchone()[0] == 0
            assert conn.execute("select count(*) from public.interventions where student_id = %s", (sid,)).fetchone()[0] == 0
            assert conn.execute("select count(*) from public.intervention_notes").fetchone()[0] == 0 or who == "teacher2"
    with as_user(db_url, seed["student1"]["id"]) as conn:
        assert conn.execute("select count(*) from public.warning_settings").fetchone()[0] == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("select public.acknowledge_warning(%s)", (sid,))
    with as_user(db_url, seed["teacher1"]["id"]) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("update public.student_warnings set category = 'on_track'")


def test_only_administrators_change_thresholds(client, auth_header, m4):
    teacher_view = client.get("/api/warnings/settings", headers=auth_header("teacher1")).json()
    assert teacher_view["can_edit"] is False and teacher_view["attendance_threshold"] == 75
    body = {k: v for k, v in teacher_view.items() if k not in ("updated_at", "can_edit")}
    assert client.put("/api/warnings/settings", headers=auth_header("teacher1"), json=body).status_code == 403
    bad = client.put("/api/warnings/settings", headers=auth_header("admin"), json=body | {"attendance_severe": 90})
    assert bad.status_code == 422
    try:
        res = client.put("/api/warnings/settings", headers=auth_header("admin"), json=body | {"exam_benchmark": 20})
        assert res.status_code == 200 and res.json()["exam_benchmark"] == 20 and res.json()["can_edit"]
        detail = client.get(f"/api/warnings/students/{m4['struggling']}", headers=auth_header("admin")).json()
        assert "low_exam_average" not in {i["code"] for i in detail["indicators"]}  # 35-42% is above a 20% benchmark
    finally:
        client.put("/api/warnings/settings", headers=auth_header("admin"), json=body)


# ------------------------------------------------------------------ the student's gentle view
def test_student_check_in_is_gentle_and_has_no_labels():
    from dataclasses import asdict

    from app.warnings import student_check_in

    ev = evaluate(work(9, missing=4, pct=55), exams(46, 50), attendance(31, 19), DEFAULTS, NOW)
    view = student_check_in(ev.category, [asdict(i) for i in ev.indicators], ev.metrics, DEFAULTS)
    text = json.dumps(view)
    assert view["status"] == "check_in" and view["focus"] and view["tips"]
    assert "Your attendance is 62%. Aim for at least 75%." in [f["text"] for f in view["focus"]]
    for word in ("Support Recommended", "Needs Attention", "score", "points", "drop out"):
        assert word not in text
    healthy = student_check_in("on_track", [], {}, DEFAULTS)
    assert healthy["status"] == "on_track" and healthy["focus"] == []


def test_students_see_only_their_own_gentle_check_in(client, auth_header):
    res = client.get("/api/warnings/me", headers=auth_header("student1"))
    assert res.status_code == 200, res.text
    assert set(res.json()) == {"status", "headline", "message", "focus", "tips", "evaluated_at"}
    assert res.json()["status"] in ("on_track", "check_in")
    assert client.get("/api/warnings/me", headers=auth_header("teacher1")).status_code == 403
    assert client.get("/api/warnings/me").status_code == 401
