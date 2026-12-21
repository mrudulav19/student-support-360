"""Milestone 3 completion tests against a LIVE Supabase project and running API.

Usage (from backend/, with the API running and seed_demo already run):
    python -m scripts.verify_milestone3

Reads backend/.env. Creates a temporary synthetic student and course with known
records, checks every dashboard number against them, then deletes both.
"""

import secrets
import sys
from datetime import UTC, date, datetime, timedelta

from scripts.seed_demo import ADMIN, STUDENTS, TEACHERS, email
from scripts.supabase_http import SignInError, env, key_headers, password_sign_in, sign_out, supabase_url
from scripts.verify_milestone1 import TIMEOUT, RetryingClient, check, results


def main() -> None:
    url = supabase_url()
    public_key = env("SUPABASE_PUBLISHABLE_KEY", "SUPABASE_ANON_KEY", "VITE_SUPABASE_PUBLISHABLE_KEY")
    service_key = env("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEY")
    password = env("DEMO_PASSWORD")
    api = RetryingClient(base_url=env("API_URL", default="http://localhost:8000").rstrip("/"), timeout=TIMEOUT)
    rest = RetryingClient(base_url=f"{url}/rest/v1", timeout=TIMEOUT)

    try:
        tokens = {
            role: password_sign_in(url, public_key, email(handle), password)["access_token"]
            for role, handle in (("admin", ADMIN[0]), ("teacher", TEACHERS[0][0]), ("alex", STUDENTS[0][0]), ("sam", STUDENTS[1][0]))
        }
    except SignInError as exc:
        sys.exit(str(exc))

    def h(role: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {tokens[role]}"}

    now = datetime.now(UTC)
    tag = secrets.token_hex(3).upper()
    temp_student: dict = {}
    temp_course: dict = {}
    ids: dict = {}
    try:
        check("API is up and connected to the database", lambda: api.get("/api/health").json()["database"] == "ok")

        def setup():
            student = api.post("/api/students", headers=h("admin"), json={
                "full_name": f"Verify Student {tag}", "email": f"ss360.verify.{tag.lower()}@example.com",
                "program": "B.Tech Computer Science", "department": "Computer Science", "semester": 3,
                "enrollment_year": 2025, "account_status": "active"})
            temp_student.update(student.json())
            teacher_id = next(t["id"] for t in api.get("/api/teachers", headers=h("admin")).json() if t["email"] == email(TEACHERS[0][0]))
            course = api.post("/api/courses", headers=h("admin"),
                              json={"code": f"VER3-{tag}", "title": "Dashboard Verification", "teacher_id": teacher_id})
            temp_course.update(course.json())
            ids["alex"] = api.get("/api/me", headers=h("alex")).json()["student"]["id"]
            ids["sam"] = api.get("/api/me", headers=h("sam")).json()["student"]["id"]
            enrol = api.post(f"/api/courses/{temp_course['id']}/enrollments", headers=h("admin"),
                             json={"student_ids": [ids["alex"], temp_student["id"]]})
            return (student.status_code == 201 and course.status_code == 201 and enrol.status_code == 200,
                    f"{student.text[:100]} {course.text[:100]} {enrol.text[:100]}")
        check("Set up a temporary course with two students", setup)
        cid = temp_course.get("id")
        alex, other = ids.get("alex"), temp_student.get("id")

        def records():
            def assignment(title, days):
                return api.post(f"/api/courses/{cid}/assignments", headers=h("teacher"), json={
                    "title": title, "max_marks": 20, "due_at": (now + timedelta(days=days)).isoformat()}).json()["id"]
            ids["a1"] = assignment("Verify A1", -6)
            ids["a2"] = assignment("Verify A2", -2)
            assignment("Verify A3", 5)
            graded = api.put(f"/api/assignments/{ids['a1']}/submissions/{alex}", headers=h("teacher"), json={
                "status": "graded", "marks_obtained": 16, "submitted_at": (now - timedelta(days=7)).isoformat()})
            for days_ago, status in ((4, "present"), (3, "absent"), (2, "leave"), (1, "present")):
                api.put(f"/api/courses/{cid}/attendance", headers=h("teacher"), json={
                    "date": (date.today() - timedelta(days=days_ago)).isoformat(),
                    "records": [{"student_id": alex, "status": status}, {"student_id": other, "status": "absent"}]})
            exam = api.post(f"/api/courses/{cid}/exams", headers=h("teacher"), json={
                "name": "Verify exam", "max_marks": 50, "exam_date": (date.today() - timedelta(days=1)).isoformat()}).json()
            result = api.put(f"/api/exams/{exam['id']}/results/{alex}", headers=h("teacher"), json={"marks_obtained": 30})
            return (graded.status_code == 200 and result.status_code == 200, f"{graded.text[:100]} {result.text[:100]}")
        check("Record assignments, attendance and an exam result", records)

        def student_dashboard():
            body = api.get("/api/analytics/me", params={"course_id": cid}, headers=h("alex")).json()
            s = body["summary"]
            got = (s["total_assignments"], s["submitted_assignments"], s["missing_assignments"], s["late_submissions"],
                   s["assignment_average"], s["attendance_percentage"], s["exam_average"], len(body["upcoming"]),
                   body["overall_performance"])
            return (got == (3, 1, 1, 0, 80.0, 66.7, 60.0, 1, 69.3), str(got))
        check("Student dashboard values are correct (80% assignments, 66.7% attendance, 60% exam, 69.3% overall)",
              student_dashboard)

        def matches_database():
            service = key_headers(service_key)
            assignments = rest.get("/assignments", params={"select": "id,due_at", "course_id": f"eq.{cid}"}, headers=service).json()
            subs = rest.get("/assignment_submissions", params={
                "select": "assignment_id,status", "student_id": f"eq.{alex}",
                "assignment_id": f"in.({','.join(a['id'] for a in assignments)})"}, headers=service).json()
            submitted = {x["assignment_id"] for x in subs if x["status"] != "not_submitted"}
            missing = sum(1 for a in assignments
                          if datetime.fromisoformat(a["due_at"]) < datetime.now(UTC) and a["id"] not in submitted)
            att = rest.get("/attendance_records", params={"select": "status", "course_id": f"eq.{cid}",
                                                          "student_id": f"eq.{alex}"}, headers=service).json()
            present = sum(1 for r in att if r["status"] == "present")
            absent = sum(1 for r in att if r["status"] == "absent")
            s = api.get("/api/analytics/me", params={"course_id": cid}, headers=h("alex")).json()["summary"]
            ok = (s["missing_assignments"] == missing and s["present"] == present and s["absent"] == absent
                  and s["total_assignments"] == len(assignments))
            return (ok, f"database: missing={missing} present={present} absent={absent}; dashboard: {s}")
        check("Dashboard values match the database records (read through Supabase)", matches_database)

        def same_as_profile():
            dashboard = api.get("/api/analytics/me", headers=h("alex")).json()["summary"]
            profile = api.get(f"/api/students/{alex}", headers=h("alex")).json()["summary"]
            return (dashboard == profile, f"{dashboard} vs {profile}")
        check("Unfiltered dashboard matches the student profile summary", same_as_profile)

        def teacher_dashboard():
            body = api.get("/api/analytics/teaching", params={"course_id": cid}, headers=h("teacher")).json()
            st = body["stats"]
            flagged = {s["student_id"] for s in body["students"] if s["reasons"]}
            got = (st["total_students"], st["missing_assignments"], st["students_with_missing"], st["attendance_average"])
            return (got == (2, 3, 2, 28.6) and other in flagged, f"{got} flagged={len(flagged)}")
        check("Teacher dashboard counts missing work per student and flags students requiring attention", teacher_dashboard)

        def charts_update():
            before = api.get("/api/analytics/me", params={"course_id": cid}, headers=h("alex")).json()
            api.put(f"/api/assignments/{ids['a2']}/submissions/{alex}", headers=h("teacher"), json={
                "status": "graded", "marks_obtained": 10, "submitted_at": (now - timedelta(days=1)).isoformat()})
            after = api.get("/api/analytics/me", params={"course_id": cid}, headers=h("alex")).json()
            chart = {p["title"]: p["percentage"] for p in after["assignment_chart"]}
            s = after["summary"]
            ok = (before["summary"]["missing_assignments"] == 1 and s["missing_assignments"] == 0 and s["late_submissions"] == 1
                  and s["assignment_average"] == 65.0 and chart.get("Verify A2") == 50.0)
            return (ok, f"after: {s} chart={chart}")
        check("Charts and totals update when a record changes", charts_update)

        check("Students cannot view another student's dashboard", lambda: (
            api.get(f"/api/analytics/students/{ids['sam']}", headers=h("alex")).status_code == 403
            and api.get("/api/analytics/teaching", headers=h("alex")).status_code == 403))

        def teacher_scope():
            courses = api.get("/api/courses", headers=h("admin")).json()
            other_course = next((c["id"] for c in courses if c["code"] == "MA201"), None)
            status = api.get("/api/analytics/teaching", params={"course_id": other_course}, headers=h("teacher")).status_code
            return (other_course is not None and status == 404, f"MA201={other_course} status={status}")
        check("Teachers cannot see analytics for another teacher's course", teacher_scope)
    finally:
        try:
            if temp_course.get("id"):
                api.delete(f"/api/courses/{temp_course['id']}", headers=h("admin"))
            if temp_student.get("id"):
                rest.delete("/students", params={"id": f"eq.{temp_student['id']}"}, headers=key_headers(service_key))
            print("cleaned up temporary course and student")
            for token in tokens.values():
                sign_out(url, public_key, token)
        except Exception as exc:  # cleanup problems must not hide the results
            print(f"warning: cleanup did not finish ({exc}). Delete code VER3-{tag} and 'Verify Student {tag}' by hand.")

    failed = [name for name, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
