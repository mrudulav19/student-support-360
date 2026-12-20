"""Milestone 2: student management and academic records (API + database rules)."""

import json
import uuid
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta

import psycopg
import pytest

NOW = datetime.now(UTC)
PAST_DUE = (NOW - timedelta(days=3)).isoformat()
FUTURE_DUE = (NOW + timedelta(days=7)).isoformat()
TODAY = date.today()


def uniq(prefix: str) -> str:
    return f"{prefix}{uuid.uuid4().hex[:6]}".upper()


@contextmanager
def as_user(db_url: str, user_id):
    with psycopg.connect(db_url) as conn:
        with conn.transaction():
            conn.execute("select set_config('request.jwt.claims', %s, true)", (json.dumps({"sub": str(user_id)}),))
            conn.execute("set local role authenticated")
            yield conn


@pytest.fixture(scope="module")
def course(client, seed, db_url):
    """A fresh course taught by teacher1 with student1 and student2 enrolled."""
    from tests.conftest import make_token, new_session

    def hdr(name):
        uid = seed[name]["id"]
        return {"Authorization": f"Bearer {make_token(uid, session_id=new_session(db_url, uid))}"}

    res = client.post(
        "/api/courses",
        json={"code": uniq("M2-"), "title": "Records Test Course", "department": "Computer Science",
              "semester": 3, "credits": 4, "teacher_id": str(seed["teacher1"]["teacher_id"])},
        headers=hdr("admin"),
    )
    assert res.status_code == 201, res.text
    course_id = res.json()["id"]
    res = client.post(
        f"/api/courses/{course_id}/enrollments",
        json={"student_ids": [str(seed["student1"]["student_id"]), str(seed["student2"]["student_id"])]},
        headers=hdr("admin"),
    )
    assert res.status_code == 200, res.text
    return course_id


# --------------------------------------------------------------------- students
def new_student_payload(**overrides):
    tag = uuid.uuid4().hex[:6]
    payload = {
        "full_name": f"Jamie Rowe {tag}",
        "email": f"jamie.{tag}@example.com",
        "program": "B.Tech Computer Science",
        "department": "Computer Science",
        "semester": 2,
        "enrollment_year": 2026,
        "account_status": "active",
    }
    return payload | overrides


def test_admin_creates_views_and_updates_a_student(client, auth_header):
    created = client.post("/api/students", json=new_student_payload(), headers=auth_header("admin"))
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["student_code"].startswith("STU") and body["has_account"] is False
    assert body["program"] == "B.Tech Computer Science" and body["summary"]["total_assignments"] == 0

    updated = client.patch(
        f"/api/students/{body['id']}",
        json={"semester": 3, "account_status": "inactive", "department": "Mathematics", "student_code": "CS-2026-001"},
        headers=auth_header("admin"),
    )
    assert updated.status_code == 200, updated.text
    # Persisted: read back in a new request.
    again = client.get(f"/api/students/{body['id']}", headers=auth_header("admin")).json()
    assert (again["semester"], again["account_status"], again["department"], again["student_code"]) == (
        3, "inactive", "Mathematics", "CS-2026-001")


@pytest.mark.parametrize("override,code", [
    ({"email": "not-an-email"}, 422),
    ({"full_name": "  "}, 422),
    ({"semester": 13}, 422),
    ({"enrollment_year": 1800}, 422),
    ({"account_status": "expelled"}, 422),
    ({"student_code": "bad code!"}, 422),
])
def test_student_validation(client, auth_header, override, code):
    assert client.post("/api/students", json=new_student_payload(**override), headers=auth_header("admin")).status_code == code


def test_duplicate_student_email_and_code_are_rejected(client, auth_header):
    first = client.post("/api/students", json=new_student_payload(student_code=uniq("DUP")), headers=auth_header("admin")).json()
    dup_email = client.post("/api/students", json=new_student_payload(email=first["email"].upper()), headers=auth_header("admin"))
    assert dup_email.status_code == 409 and "email" in dup_email.json()["detail"]
    dup_code = client.post("/api/students", json=new_student_payload(student_code=first["student_code"]), headers=auth_header("admin"))
    assert dup_code.status_code == 409 and "student ID" in dup_code.json()["detail"]


def test_only_admins_create_or_edit_students(client, auth_header, seed):
    for name in ("teacher1", "student1"):
        assert client.post("/api/students", json=new_student_payload(), headers=auth_header(name)).status_code == 403
        res = client.patch(f"/api/students/{seed['student1']['student_id']}", json={"semester": 9}, headers=auth_header(name))
        assert res.status_code == 403


def test_directory_scoped_by_role(client, auth_header, seed):
    admin_view = {s["id"] for s in client.get("/api/students", headers=auth_header("admin")).json()}
    teacher_view = {s["id"] for s in client.get("/api/students", headers=auth_header("teacher1")).json()}
    assert {str(seed[k]["student_id"]) for k in ("student1", "student2", "student3")} <= admin_view
    assert str(seed["student3"]["student_id"]) not in teacher_view
    assert str(seed["student1"]["student_id"]) in teacher_view
    assert client.get("/api/students", headers=auth_header("student1")).status_code == 403


def test_directory_filters(client, auth_header):
    s = client.post("/api/students", json=new_student_payload(department="Physics", semester=5, account_status="suspended"),
                    headers=auth_header("admin")).json()
    by_search = client.get("/api/students", params={"search": s["student_code"]}, headers=auth_header("admin")).json()
    assert [x["id"] for x in by_search] == [s["id"]]
    filtered = client.get("/api/students", params={"department": "Physics", "semester": 5, "account_status": "suspended"},
                          headers=auth_header("admin")).json()
    assert s["id"] in {x["id"] for x in filtered}
    assert all(x["department"] == "Physics" and x["semester"] == 5 for x in filtered)


def test_student_profile_visibility(client, auth_header, seed):
    own = client.get(f"/api/students/{seed['student1']['student_id']}", headers=auth_header("student1"))
    assert own.status_code == 200 and own.json()["can_edit"] is False
    assert client.get(f"/api/students/{seed['student2']['student_id']}", headers=auth_header("student1")).status_code == 404
    assert client.get(f"/api/students/{seed['student3']['student_id']}", headers=auth_header("teacher1")).status_code == 404
    for path in ("assignments", "attendance", "exams"):
        assert client.get(f"/api/students/{seed['student2']['student_id']}/{path}", headers=auth_header("student1")).status_code == 404


def test_record_created_before_signup_is_linked_after_email_confirmation(client, auth_header, db_url):
    record = client.post("/api/students", json=new_student_payload(), headers=auth_header("admin")).json()
    uid = uuid.uuid4()
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("insert into auth.users (id, email) values (%s, %s)", (uid, record["email"]))
        assert conn.execute("select count(*) from public.students where lower(email) = %s", (record["email"],)).fetchone()[0] == 1
        assert conn.execute("select profile_id from public.students where id = %s", (record["id"],)).fetchone()[0] is None
        conn.execute("update auth.users set email_confirmed_at = now() where id = %s", (uid,))
        assert conn.execute("select profile_id from public.students where id = %s", (record["id"],)).fetchone()[0] == uid


def test_linked_student_email_cannot_be_changed_by_admin(client, auth_header, seed):
    res = client.patch(f"/api/students/{seed['student1']['student_id']}", json={"email": "other@example.com"},
                       headers=auth_header("admin"))
    assert res.status_code == 422


# ---------------------------------------------------------------- courses / terms
def test_terms_crud_and_validation(client, auth_header):
    bad = client.post("/api/terms", json={"name": "Backwards", "start_date": "2027-06-01", "end_date": "2027-01-01"},
                      headers=auth_header("admin"))
    assert bad.status_code == 422
    name = f"Odd Semester {uuid.uuid4().hex[:4]}"
    term = client.post("/api/terms", json={"name": name, "start_date": "2026-07-01", "end_date": "2026-12-15", "status": "active"},
                       headers=auth_header("admin"))
    assert term.status_code == 201
    assert client.post("/api/terms", json={"name": name, "start_date": "2026-07-01", "end_date": "2026-12-15"},
                       headers=auth_header("admin")).status_code == 409
    tid = term.json()["id"]
    upd = client.put(f"/api/terms/{tid}", json={"name": name, "start_date": "2026-07-01", "end_date": "2026-12-20", "status": "completed"},
                     headers=auth_header("admin"))
    assert upd.json()["status"] == "completed"
    assert client.post("/api/terms", json={"name": "X term", "start_date": "2026-01-01", "end_date": "2026-02-01"},
                       headers=auth_header("teacher1")).status_code == 403
    assert client.get("/api/terms", headers=auth_header("student1")).status_code == 200
    assert client.delete(f"/api/terms/{tid}", headers=auth_header("admin")).status_code == 204


def test_course_management(client, auth_header, seed):
    term = client.post("/api/terms", json={"name": f"Even {uuid.uuid4().hex[:4]}", "start_date": "2027-01-05", "end_date": "2027-05-30"},
                       headers=auth_header("admin")).json()
    code = uniq("CM-")
    res = client.post("/api/courses", json={"code": code.lower(), "title": "Operating Systems", "teacher_id": str(seed["teacher2"]["teacher_id"]),
                                            "term_id": term["id"]}, headers=auth_header("admin"))
    assert res.status_code == 201, res.text
    course = res.json()
    assert course["code"] == code and course["teacher_name"] == "Jordan Okafor" and course["term_name"] == term["name"]
    assert client.post("/api/courses", json={"code": code, "title": "Duplicate"}, headers=auth_header("admin")).status_code == 409
    assert client.post("/api/courses", json={"code": uniq("T-"), "title": "Ghost", "teacher_id": str(uuid.uuid4())},
                       headers=auth_header("admin")).status_code == 422
    assert client.post("/api/courses", json={"code": uniq("T-"), "title": "Nope"}, headers=auth_header("teacher1")).status_code == 403

    patched = client.patch(f"/api/courses/{course['id']}", json={"title": "Operating Systems II", "teacher_id": None},
                           headers=auth_header("admin")).json()
    assert patched["title"] == "Operating Systems II" and patched["teacher_id"] is None
    assert client.get("/api/courses", params={"term_id": term["id"]}, headers=auth_header("admin")).json()[0]["id"] == course["id"]
    assert client.delete(f"/api/courses/{course['id']}", headers=auth_header("admin")).status_code == 204
    assert client.get(f"/api/courses/{course['id']}", headers=auth_header("admin")).status_code == 404


def test_course_lists_are_scoped(client, auth_header, seed, course):
    teacher_codes = {c["id"] for c in client.get("/api/courses", headers=auth_header("teacher1")).json()}
    assert course in teacher_codes and str(seed["courses"]["MA102"]) not in teacher_codes
    student3 = {c["id"] for c in client.get("/api/courses", headers=auth_header("student3")).json()}
    assert student3 == {str(seed["courses"]["MA102"])}
    assert client.get(f"/api/courses/{course}", headers=auth_header("student3")).status_code == 404
    assert client.get(f"/api/courses/{course}", headers=auth_header("student1")).json()["can_manage"] is False
    assert client.get(f"/api/courses/{course}", headers=auth_header("teacher1")).json()["can_manage"] is True


def test_enrollment_management(client, auth_header, seed, course):
    sid = str(seed["student3"]["student_id"])
    roster = client.post(f"/api/courses/{course}/enrollments", json={"student_ids": [sid]}, headers=auth_header("admin")).json()
    assert sid in {r["student_id"] for r in roster}
    assert client.post(f"/api/courses/{course}/enrollments", json={"student_ids": [str(uuid.uuid4())]},
                       headers=auth_header("admin")).status_code == 422
    assert client.post(f"/api/courses/{course}/enrollments", json={"student_ids": [sid]},
                       headers=auth_header("teacher1")).status_code == 403
    assert client.delete(f"/api/courses/{course}/enrollments/{sid}", headers=auth_header("admin")).status_code == 204
    assert sid not in {r["student_id"] for r in client.get(f"/api/courses/{course}/students", headers=auth_header("teacher1")).json()}
    assert client.get(f"/api/courses/{course}/students", headers=auth_header("teacher2")).status_code == 403


# ------------------------------------------------------------------- assignments
def test_assignment_lifecycle_and_submission_statuses(client, auth_header, seed, course):
    s1, s2, s3 = (str(seed[k]["student_id"]) for k in ("student1", "student2", "student3"))
    res = client.post(f"/api/courses/{course}/assignments",
                      json={"title": "Linked lists", "max_marks": 20, "due_at": PAST_DUE}, headers=auth_header("teacher1"))
    assert res.status_code == 201, res.text
    aid = res.json()["id"]
    assert res.json()["missing"] == 2  # deadline passed, nothing submitted yet

    on_time = (NOW - timedelta(days=4)).isoformat()
    late = (NOW - timedelta(days=1)).isoformat()
    r1 = client.put(f"/api/assignments/{aid}/submissions/{s1}", json={"status": "submitted", "submitted_at": on_time},
                    headers=auth_header("teacher1")).json()
    assert r1["status"] == "submitted" and r1["is_late"] is False
    r2 = client.put(f"/api/assignments/{aid}/submissions/{s2}", json={"status": "submitted", "submitted_at": late},
                    headers=auth_header("teacher1")).json()
    assert r2["status"] == "late" and r2["is_late"] is True

    assert client.put(f"/api/assignments/{aid}/submissions/{s1}", json={"status": "graded"},
                      headers=auth_header("teacher1")).status_code == 422
    over = client.put(f"/api/assignments/{aid}/submissions/{s1}", json={"status": "graded", "marks_obtained": 25, "submitted_at": on_time},
                      headers=auth_header("teacher1"))
    assert over.status_code == 422 and "maximum" in over.json()["detail"]
    graded = client.put(f"/api/assignments/{aid}/submissions/{s1}",
                        json={"status": "graded", "marks_obtained": 15, "submitted_at": on_time, "teacher_comments": "Good work"},
                        headers=auth_header("teacher1")).json()
    assert graded["status"] == "graded" and graded["percentage"] == 75.0 and graded["teacher_comments"] == "Good work"
    graded_late = client.put(f"/api/assignments/{aid}/submissions/{s2}",
                             json={"status": "graded", "marks_obtained": 10, "submitted_at": late},
                             headers=auth_header("teacher1")).json()
    assert graded_late["is_late"] is True  # lateness is kept after grading
    not_enrolled = client.put(f"/api/assignments/{aid}/submissions/{s3}", json={"status": "submitted"}, headers=auth_header("teacher1"))
    assert not_enrolled.status_code == 422

    detail = client.get(f"/api/assignments/{aid}", headers=auth_header("teacher1")).json()
    assert (detail["submitted"], detail["late"], detail["graded"], detail["missing"], detail["average_percentage"]) == (2, 1, 2, 0, 62.5)

    mine = {a["id"]: a for a in client.get(f"/api/students/{s1}/assignments", headers=auth_header("student1")).json()}
    assert mine[aid]["status"] == "graded" and mine[aid]["marks_obtained"] == 15.0

    lower = client.patch(f"/api/assignments/{aid}", json={"max_marks": 12}, headers=auth_header("teacher1"))
    assert lower.status_code == 422


def test_assignment_permissions(client, auth_header, seed, course):
    body = {"title": "Not allowed", "max_marks": 10, "due_at": FUTURE_DUE}
    assert client.post(f"/api/courses/{course}/assignments", json=body, headers=auth_header("teacher2")).status_code == 403
    assert client.post(f"/api/courses/{course}/assignments", json=body, headers=auth_header("student1")).status_code == 403
    aid = client.post(f"/api/courses/{course}/assignments", json=body, headers=auth_header("admin")).json()["id"]
    assert client.get(f"/api/assignments/{aid}", headers=auth_header("student1")).status_code == 403
    listed = client.get(f"/api/courses/{course}/assignments", headers=auth_header("student1"))
    assert listed.status_code == 200 and aid in {a["id"] for a in listed.json()}
    assert client.get(f"/api/courses/{course}/assignments", headers=auth_header("student3")).status_code == 404
    assert client.delete(f"/api/assignments/{aid}", headers=auth_header("teacher2")).status_code == 404
    assert client.patch(f"/api/assignments/{aid}", json={"title": "Renamed"}, headers=auth_header("teacher1")).json()["title"] == "Renamed"
    assert client.delete(f"/api/assignments/{aid}", headers=auth_header("teacher1")).status_code == 204
    naive = client.post(f"/api/courses/{course}/assignments", json=body | {"due_at": "2027-01-01T10:00:00"}, headers=auth_header("teacher1"))
    assert naive.status_code == 422


def test_moving_deadline_recalculates_late_flags(client, auth_header, seed, course):
    s1 = str(seed["student1"]["student_id"])
    aid = client.post(f"/api/courses/{course}/assignments", json={"title": "Deadline shift", "max_marks": 10, "due_at": PAST_DUE},
                      headers=auth_header("teacher1")).json()["id"]
    sub = client.put(f"/api/assignments/{aid}/submissions/{s1}", json={"status": "submitted", "submitted_at": NOW.isoformat()},
                     headers=auth_header("teacher1")).json()
    assert sub["status"] == "late"
    detail = client.patch(f"/api/assignments/{aid}", json={"due_at": FUTURE_DUE}, headers=auth_header("teacher1")).json()
    row = next(s for s in detail["submissions"] if s["student_id"] == s1)
    assert row["status"] == "submitted" and row["is_late"] is False


# --------------------------------------------------------------------- attendance
def test_attendance_recording_and_percentages(client, auth_header, seed, course):
    s1, s2, s3 = (str(seed[k]["student_id"]) for k in ("student1", "student2", "student3"))
    days = [TODAY - timedelta(days=d) for d in (4, 3, 2, 1)]
    marks = ["present", "present", "absent", "leave"]
    for day, status in zip(days, marks, strict=True):
        res = client.put(f"/api/courses/{course}/attendance",
                         json={"date": day.isoformat(), "records": [{"student_id": s1, "status": status},
                                                                     {"student_id": s2, "status": "present"}]},
                         headers=auth_header("teacher1"))
        assert res.status_code == 200, res.text
    # Correcting a day overwrites, it does not duplicate.
    client.put(f"/api/courses/{course}/attendance",
               json={"date": days[0].isoformat(), "records": [{"student_id": s1, "status": "present", "remarks": "Corrected"}]},
               headers=auth_header("teacher1"))
    sheet = client.get(f"/api/courses/{course}/attendance", params={"date": days[0].isoformat()}, headers=auth_header("teacher1")).json()
    assert {r["student_id"]: r["remarks"] for r in sheet["rows"]}[s1] == "Corrected"

    summary = client.get(f"/api/courses/{course}/attendance/summary", headers=auth_header("teacher1")).json()
    per_student = {s["student_id"]: s for s in summary["students"]}
    assert (per_student[s1]["present"], per_student[s1]["absent"], per_student[s1]["leave"]) == (2, 1, 1)
    assert per_student[s1]["percentage"] == 66.7  # 2 / (2 + 1); leave excluded
    assert per_student[s2]["percentage"] == 100.0
    assert len(summary["history"]) == 4

    mine = client.get(f"/api/students/{s1}/attendance", headers=auth_header("student1")).json()
    assert len([r for r in mine["records"] if r["course_id"] == course]) == 4
    assert next(c for c in mine["courses"] if c["course_id"] == course)["percentage"] == 66.7

    future = (TODAY + timedelta(days=1)).isoformat()
    assert client.put(f"/api/courses/{course}/attendance", json={"date": future, "records": [{"student_id": s1, "status": "present"}]},
                      headers=auth_header("teacher1")).status_code == 422
    assert client.put(f"/api/courses/{course}/attendance", json={"date": TODAY.isoformat(), "records": [{"student_id": s3, "status": "present"}]},
                      headers=auth_header("teacher1")).status_code == 422
    assert client.put(f"/api/courses/{course}/attendance", json={"date": TODAY.isoformat(), "records": [{"student_id": s1, "status": "late"}]},
                      headers=auth_header("teacher1")).status_code == 422
    assert client.get(f"/api/courses/{course}/attendance/summary", headers=auth_header("teacher2")).status_code == 403
    assert client.get(f"/api/courses/{course}/attendance/summary", headers=auth_header("student1")).status_code == 403


# -------------------------------------------------------------------------- exams
def test_exam_results_and_percentages(client, auth_header, seed, course):
    s1, s2 = (str(seed[k]["student_id"]) for k in ("student1", "student2"))
    res = client.post(f"/api/courses/{course}/exams", json={"name": "Mid-term", "max_marks": 50, "exam_date": TODAY.isoformat()},
                      headers=auth_header("teacher1"))
    assert res.status_code == 201, res.text
    eid = res.json()["id"]
    assert client.put(f"/api/exams/{eid}/results/{s1}", json={"marks_obtained": 60}, headers=auth_header("teacher1")).status_code == 422
    assert client.put(f"/api/exams/{eid}/results/{s1}", json={"marks_obtained": -1}, headers=auth_header("teacher1")).status_code == 422
    r1 = client.put(f"/api/exams/{eid}/results/{s1}", json={"marks_obtained": 40, "remarks": "Strong"}, headers=auth_header("teacher1")).json()
    assert r1["percentage"] == 80.0
    client.put(f"/api/exams/{eid}/results/{s2}", json={"marks_obtained": 30}, headers=auth_header("teacher1"))
    detail = client.get(f"/api/exams/{eid}", headers=auth_header("teacher1")).json()
    assert detail["results_entered"] == 2 and detail["average_percentage"] == 70.0 and detail["subject"] == "Records Test Course"

    mine = {e["exam_id"]: e for e in client.get(f"/api/students/{s1}/exams", headers=auth_header("student1")).json()}
    assert mine[eid]["percentage"] == 80.0 and mine[eid]["remarks"] == "Strong"
    assert client.patch(f"/api/exams/{eid}", json={"max_marks": 35}, headers=auth_header("teacher1")).status_code == 422
    # Another teacher cannot even see the exam.
    assert client.put(f"/api/exams/{eid}/results/{s1}", json={"marks_obtained": 10}, headers=auth_header("teacher2")).status_code == 404
    assert client.put(f"/api/exams/{eid}/results/{s1}", json={"marks_obtained": 10}, headers=auth_header("student1")).status_code == 403
    assert client.delete(f"/api/exams/{eid}/results/{s2}", headers=auth_header("teacher1")).status_code == 204
    assert client.get(f"/api/exams/{eid}", headers=auth_header("teacher1")).json()["results_entered"] == 1


def test_student_summary_matches_records(client, auth_header, seed, course):
    """Runs after the tests above (same module) and checks the combined numbers for student1 in this course."""
    s1 = seed["student1"]["student_id"]
    detail = client.get(f"/api/students/{s1}", headers=auth_header("teacher1")).json()
    summary = detail["summary"]
    assignments = client.get(f"/api/students/{s1}/assignments", headers=auth_header("teacher1")).json()
    marked = [a["percentage"] for a in assignments if a["percentage"] is not None]
    assert summary["total_assignments"] == len(assignments)
    assert summary["missing_assignments"] == sum(a["is_missing"] for a in assignments)
    assert summary["late_submissions"] == sum(a["is_late"] for a in assignments)
    assert summary["assignment_average"] == round(sum(marked) / len(marked), 1)
    exams = [e for e in client.get(f"/api/students/{s1}/exams", headers=auth_header("teacher1")).json() if e["percentage"] is not None]
    assert summary["exams_taken"] == len(exams)
    attendance = client.get(f"/api/students/{s1}/attendance", headers=auth_header("teacher1")).json()
    assert summary["attendance_percentage"] == attendance["overall_percentage"]


# ----------------------------------------------------------- database (RLS) rules
def test_students_cannot_write_academic_records(db_url, seed, course):
    s1 = seed["student1"]["student_id"]
    with as_user(db_url, seed["teacher1"]["id"]) as conn:
        aid = conn.execute("insert into public.assignments (course_id, title, max_marks, due_at) values (%s, 'RLS check', 10, now()) returning id",
                           (course,)).fetchone()[0]
        eid = conn.execute("insert into public.exams (course_id, name, max_marks, exam_date) values (%s, 'RLS exam', 10, current_date) returning id",
                           (course,)).fetchone()[0]
    statements = [
        ("insert into public.assignment_submissions (assignment_id, student_id, status, marks_obtained) values (%s, %s, 'graded', 10)", (aid, s1)),
        ("insert into public.attendance_records (course_id, student_id, date, status) values (%s, %s, current_date, 'present')", (course, s1)),
        ("insert into public.exam_results (exam_id, student_id, marks_obtained) values (%s, %s, 10)", (eid, s1)),
        ("insert into public.assignments (course_id, title, max_marks, due_at) values (%s, 'Mine', 10, now())", (course,)),
    ]
    for statement, params in statements:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with as_user(db_url, seed["student1"]["id"]) as conn:
                conn.execute(statement, params)


def test_students_and_other_teachers_cannot_read_others_records(db_url, seed, course):
    with as_user(db_url, seed["student2"]["id"]) as conn:
        others = conn.execute("select count(*) from public.attendance_records where student_id <> %s",
                              (seed["student2"]["student_id"],)).fetchone()[0]
        other_results = conn.execute("select count(*) from public.exam_results where student_id <> %s",
                                     (seed["student2"]["student_id"],)).fetchone()[0]
    assert others == 0 and other_results == 0
    with as_user(db_url, seed["teacher2"]["id"]) as conn:
        assert conn.execute("select count(*) from public.attendance_records where course_id = %s", (course,)).fetchone()[0] == 0
        assert conn.execute("select count(*) from public.assignment_submissions s join public.assignments a on a.id = s.assignment_id"
                            " where a.course_id = %s", (course,)).fetchone()[0] == 0
    with as_user(db_url, seed["student3"]["id"]) as conn:
        assert conn.execute("select count(*) from public.assignments where course_id = %s", (course,)).fetchone()[0] == 0


def test_anon_cannot_read_academic_tables(db_url):
    for table in ("academic_terms", "assignments", "assignment_submissions", "attendance_records", "exams", "exam_results"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with psycopg.connect(db_url) as conn, conn.transaction():
                conn.execute("set local role anon")
                conn.execute(f"select * from public.{table}")
