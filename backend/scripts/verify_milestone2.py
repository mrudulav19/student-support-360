"""Milestone 2 completion tests against a LIVE Supabase project and running API.

Usage (from backend/, with the API running and seed_demo already run):
    python -m scripts.verify_milestone2

Reads backend/.env. Creates a temporary synthetic student and course and deletes them at the end.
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

    tag = secrets.token_hex(3).upper()
    temp_student: dict = {}
    temp_course: dict = {}
    try:
        check("API is up and connected to the database", lambda: api.get("/api/health").json()["database"] == "ok")

        def create_student():
            res = api.post("/api/students", headers=h("admin"), json={
                "full_name": f"Verify Student {tag}", "email": f"ss360.verify.{tag.lower()}@example.com",
                "program": "B.Tech Computer Science", "department": "Computer Science", "semester": 2,
                "enrollment_year": 2026, "account_status": "active"})
            temp_student.update(res.json())
            return (res.status_code == 201, res.text[:200])
        check("Create a student", create_student)
        check("Update a student and the change persists", lambda: (
            api.patch(f"/api/students/{temp_student['id']}", headers=h("admin"), json={"semester": 3}).status_code == 200
            and api.get(f"/api/students/{temp_student['id']}", headers=h("admin")).json()["semester"] == 3))
        check("View students in the directory (search)", lambda: [s["id"] for s in api.get(
            "/api/students", params={"search": tag}, headers=h("admin")).json()] == [temp_student["id"]])
        check("Teachers cannot create students", lambda: api.post("/api/students", headers=h("teacher"), json={
            "full_name": "Nope", "email": "nope@example.com"}).status_code == 403)

        teacher_id = next(t["id"] for t in api.get("/api/teachers", headers=h("admin")).json() if t["email"] == email(TEACHERS[0][0]))
        alex_id = api.get("/api/me", headers=h("alex")).json()["student"]["id"]

        def create_course():
            res = api.post("/api/courses", headers=h("admin"), json={"code": f"VER-{tag}", "title": "Verification Course", "teacher_id": teacher_id})
            temp_course.update(res.json())
            enrol = api.post(f"/api/courses/{temp_course['id']}/enrollments", headers=h("admin"),
                             json={"student_ids": [alex_id, temp_student["id"]]})
            return (res.status_code == 201 and enrol.status_code == 200, f"{res.text[:120]} {enrol.text[:120]}")
        check("Create a course and enroll students", create_course)
        cid = temp_course.get("id")

        due = (datetime.now(UTC) - timedelta(days=2)).isoformat()
        assignment = api.post(f"/api/courses/{cid}/assignments", headers=h("teacher"),
                              json={"title": "Verification assignment", "max_marks": 20, "due_at": due}).json()
        check("Teacher creates an assignment", lambda: "id" in assignment)

        def record_submissions():
            on_time = api.put(f"/api/assignments/{assignment['id']}/submissions/{alex_id}", headers=h("teacher"), json={
                "status": "graded", "marks_obtained": 15, "submitted_at": (datetime.now(UTC) - timedelta(days=3)).isoformat(),
                "teacher_comments": "Verified"}).json()
            late = api.put(f"/api/assignments/{assignment['id']}/submissions/{temp_student['id']}", headers=h("teacher"), json={
                "status": "submitted", "submitted_at": datetime.now(UTC).isoformat()}).json()
            return (on_time["percentage"] == 75.0 and late["status"] == "late", f"{on_time} {late}")
        check("Record submissions (graded, and late detected automatically)", record_submissions)
        check("Marks above the maximum are rejected", lambda: api.put(
            f"/api/assignments/{assignment['id']}/submissions/{alex_id}", headers=h("teacher"),
            json={"status": "graded", "marks_obtained": 30}).status_code == 422)

        def attendance():
            for days_ago, status in ((2, "present"), (1, "absent")):
                day = (date.today() - timedelta(days=days_ago)).isoformat()
                api.put(f"/api/courses/{cid}/attendance", headers=h("teacher"),
                        json={"date": day, "records": [{"student_id": alex_id, "status": status}]})
            rows = api.get(f"/api/courses/{cid}/attendance/summary", headers=h("teacher")).json()["students"]
            alex = next(r for r in rows if r["student_id"] == alex_id)
            return (alex["percentage"] == 50.0 and alex["present"] == 1 and alex["absent"] == 1, str(alex))
        check("Record attendance and calculate the percentage", attendance)

        def exam():
            created = api.post(f"/api/courses/{cid}/exams", headers=h("teacher"),
                               json={"name": "Verification exam", "max_marks": 50, "exam_date": date.today().isoformat()}).json()
            result = api.put(f"/api/exams/{created['id']}/results/{alex_id}", headers=h("teacher"),
                             json={"marks_obtained": 40, "remarks": "Verified"}).json()
            return (result["percentage"] == 80.0, str(result))
        check("Enter examination results", exam)

        def student_sees_own():
            a = [x for x in api.get(f"/api/students/{alex_id}/assignments", headers=h("alex")).json() if x["course_id"] == cid]
            e = [x for x in api.get(f"/api/students/{alex_id}/exams", headers=h("alex")).json() if x["course_id"] == cid]
            return (a and a[0]["marks_obtained"] == 15 and e and e[0]["percentage"] == 80.0, f"{a} {e}")
        check("Data persists and the student sees their own records", student_sees_own)

        sam_id = api.get("/api/me", headers=h("sam")).json()["student"]["id"]
        check("Students cannot view another student's records", lambda: [
            api.get(f"/api/students/{sam_id}{p}", headers=h("alex")).status_code for p in ("", "/assignments", "/attendance", "/exams")
        ] == [404, 404, 404, 404])
        check("Students cannot create or change academic records", lambda: (
            api.post(f"/api/courses/{cid}/assignments", headers=h("alex"), json={"title": "x", "max_marks": 5, "due_at": due}).status_code == 403
            and api.put(f"/api/courses/{cid}/attendance", headers=h("alex"),
                        json={"date": date.today().isoformat(), "records": [{"student_id": alex_id, "status": "present"}]}).status_code == 403))

        def rls_rest():
            headers = key_headers(public_key) | {"Authorization": f"Bearer {tokens['alex']}"}
            others = rest.get("/attendance_records", params={"select": "student_id", "student_id": f"neq.{alex_id}"}, headers=headers).json()
            write = rest.post("/exam_results", headers=headers, json={"exam_id": assignment["id"], "student_id": alex_id, "marks_obtained": 50})
            return (others == [] and write.status_code >= 400, f"others={len(others)} write=HTTP {write.status_code}")
        check("RLS: through Supabase directly, a student reads only their own records and cannot write marks", rls_rest)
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
            print(f"warning: cleanup did not finish ({exc}). Delete code VER-{tag} and 'Verify Student {tag}' by hand.")

    failed = [name for name, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
