"""Milestone 4 completion tests against a LIVE Supabase project and running API.

Usage (from backend/, with the API running, the Milestone 4 migration applied and seed_demo run):
    python -m scripts.verify_milestone4

Reads backend/.env. Creates two temporary synthetic students in a temporary course,
changes their records step by step, checks the warning engine's response, then
deletes everything it created.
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
            for role, handle in (("admin", ADMIN[0]), ("teacher", TEACHERS[0][0]), ("other_teacher", TEACHERS[1][0]),
                                 ("alex", STUDENTS[0][0]))
        }
    except SignInError as exc:
        sys.exit(str(exc))

    def h(role: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {tokens[role]}"}

    tag = secrets.token_hex(3).upper()
    created: dict = {"students": []}
    try:
        check("API is up and connected to the database", lambda: api.get("/api/health").json()["database"] == "ok")
        check("Warning tables exist (Milestone 4 migration applied)",
              lambda: api.get("/api/warnings/settings", headers=h("admin")).status_code == 200)

        def setup():
            teacher_id = next(t["id"] for t in api.get("/api/teachers", headers=h("admin")).json() if t["email"] == email(TEACHERS[0][0]))
            course = api.post("/api/courses", headers=h("admin"), json={"code": f"VER4-{tag}", "title": "Warning Verification", "teacher_id": teacher_id})
            created["course"] = course.json().get("id")
            for key in ("healthy", "struggling"):
                res = api.post("/api/students", headers=h("admin"), json={
                    "full_name": f"Verify {key.title()} {tag}", "email": f"ss360.verify4.{key}.{tag.lower()}@example.com",
                    "department": "Computer Science", "semester": 3, "enrollment_year": 2025, "account_status": "active"})
                created[key] = res.json().get("id")
                created["students"].append(created[key])
            enrol = api.post(f"/api/courses/{created['course']}/enrollments", headers=h("admin"),
                             json={"student_ids": created["students"]})
            return (course.status_code == 201 and enrol.status_code == 200, f"{course.text[:100]} {enrol.text[:100]}")
        check("Set up a temporary course with two students", setup)
        cid = created.get("course")
        teacher = h("teacher")

        def warning(key: str) -> dict:
            return api.get(f"/api/warnings/students/{created[key]}", headers=teacher).json()

        def assignment(days_ago: int) -> str:
            return api.post(f"/api/courses/{cid}/assignments", headers=teacher, json={
                "title": f"Verify task {secrets.token_hex(2)}", "max_marks": 20,
                "due_at": (datetime.now(UTC) - timedelta(days=days_ago)).isoformat()}).json()["id"]

        def submit(aid: str, key: str, marks: float) -> None:
            api.put(f"/api/assignments/{aid}/submissions/{created[key]}", headers=teacher, json={
                "status": "graded", "marks_obtained": marks, "submitted_at": (datetime.now(UTC) - timedelta(days=30)).isoformat()})

        def attend(key: str, statuses: list[str]) -> None:
            for i, status in enumerate(statuses):
                api.put(f"/api/courses/{cid}/attendance", headers=teacher, json={
                    "date": (date.today() - timedelta(days=28 - i)).isoformat(),
                    "records": [{"student_id": created[key], "status": status}]})

        def exam(key_marks: dict[str, float], days_ago: int) -> None:
            e = api.post(f"/api/courses/{cid}/exams", headers=teacher, json={
                "name": f"Verify exam {secrets.token_hex(2)}", "max_marks": 100,
                "exam_date": (date.today() - timedelta(days=days_ago)).isoformat()}).json()
            for key, marks in key_marks.items():
                api.put(f"/api/exams/{e['id']}/results/{created[key]}", headers=teacher, json={"marks_obtained": marks})

        def healthy():
            tasks = [assignment(d) for d in (20, 15, 10)]
            for aid in tasks:
                submit(aid, "healthy", 17)
            created["tasks"] = tasks
            attend("healthy", ["present"] * 9 + ["absent"])
            exam({"healthy": 80}, 12)
            exam({"healthy": 84}, 5)
            w = warning("healthy")
            return (w["category"] == "on_track" and w["indicators"] == [], f"{w['category']} {w['indicators']}")
        check("A student with healthy indicators is On Track", healthy)

        def one_missing():
            # The struggling student has the same three tasks; submit two of them.
            for aid in created["tasks"][:2]:
                submit(aid, "struggling", 15)
            w = warning("struggling")
            return (w["category"] == "on_track" and w["metrics"]["missing_assignments"] == 1, f"{w['category']} {w['metrics']}")
        check("One missing assignment does not trigger a warning", one_missing)

        def multiple_missing():
            assignment(4)
            assignment(2)
            w = warning("struggling")
            codes = {i["code"] for i in w["indicators"]}
            return (w["category"] == "needs_attention" and "missing_assignments" in codes, f"{w['category']} {codes}")
        check("Multiple missing assignments generate a Needs Attention warning", multiple_missing)

        def low_attendance():
            attend("struggling", ["present", "absent", "absent", "present", "absent", "present", "absent", "absent", "present", "absent"])
            w = warning("struggling")
            low = [i for i in w["indicators"] if i["code"] == "low_attendance"]
            return (bool(low) and "75%" in low[0]["reason"], str(low))
        check("Low attendance triggers an attendance warning with the exact reason", low_attendance)

        def declining_exam():
            exam({"struggling": 78}, 20)
            exam({"struggling": 58}, 3)
            w = warning("struggling")
            return ("declining_exams" in {i["code"] for i in w["indicators"]}, str([i["code"] for i in w["indicators"]]))
        check("Declining examination performance is detected", declining_exam)

        def support_recommended():
            exam({"struggling": 30}, 1)
            w = warning("struggling")
            areas = {i["area"] for i in w["indicators"]}
            ok = (w["category"] == "support_recommended" and len(areas) >= 2
                  and w["suggested_actions"][0].startswith("Arrange a supportive conversation"))
            return (ok, f"{w['category']} score={w['score']} areas={areas}")
        check("Multiple persistent indicators produce Support Recommended (with reasons and a suggested action)", support_recommended)

        def history_and_recalculation():
            w = warning("struggling")
            categories = [x["category"] for x in w["history"]]
            return ({"on_track", "needs_attention", "support_recommended"} <= set(categories), str(categories))
        check("Updating records recalculated the warning each time and kept the history", history_and_recalculation)

        def acknowledge():
            res = api.post(f"/api/warnings/students/{created['struggling']}/acknowledge", headers=teacher)
            return (res.status_code == 200 and res.json()["acknowledged_at"] is not None, res.text[:200])
        check("The teacher acknowledges the warning", acknowledge)

        def interventions():
            sid = created["struggling"]
            iv = api.post(f"/api/students/{sid}/interventions", headers=teacher, json={
                "title": "Supportive conversation", "note": "Synthetic verification note."}).json()
            no_date = api.patch(f"/api/interventions/{iv['id']}", headers=teacher, json={"status": "follow_up_scheduled"}).status_code
            follow = (date.today() + timedelta(days=7)).isoformat()
            scheduled = api.patch(f"/api/interventions/{iv['id']}", headers=teacher,
                                  json={"status": "follow_up_scheduled", "follow_up_date": follow}).json()
            resolved = api.patch(f"/api/interventions/{iv['id']}", headers=teacher, json={"status": "resolved", "note": "Done."}).json()
            ok = (iv["status"] == "pending" and no_date == 422 and scheduled["follow_up_date"] == follow
                  and resolved["status"] == "resolved" and len(resolved["notes"]) == 3)
            return (ok, f"no_date={no_date} notes={len(resolved.get('notes', []))}")
        check("Interventions: notes, follow-up scheduling and status updates", interventions)

        def filtered():
            body = api.get("/api/warnings", params={"course_id": cid, "category": "support_recommended"}, headers=teacher).json()
            return ([s["student_id"] for s in body["students"]] == [created["struggling"]], str(body.get("counts")))
        check("Teachers filter flagged students by warning category", filtered)

        def privacy():
            sid = created["struggling"]
            api_codes = [api.get(p, headers=h("alex")).status_code for p in ("/api/warnings", f"/api/warnings/students/{sid}", "/api/interventions")]
            other = api.get(f"/api/warnings/students/{sid}", headers=h("other_teacher")).status_code
            headers = key_headers(public_key) | {"Authorization": f"Bearer {tokens['alex']}"}
            rows = rest.get("/student_warnings", params={"select": "student_id"}, headers=headers).json()
            notes = rest.get("/intervention_notes", params={"select": "id"}, headers=headers).json()
            ok = api_codes == [403, 403, 403] and other == 404 and rows == [] and notes == []
            return (ok, f"student={api_codes} other_teacher={other} rest_rows={len(rows)} rest_notes={len(notes)}")
        check("Students and other teachers cannot see warnings or interventions (API and Supabase RLS)", privacy)

        def gentle_view():
            res = api.get("/api/warnings/me", headers=h("alex"))
            body = res.json()
            ok = (res.status_code == 200 and set(body) == {"status", "headline", "message", "focus", "tips", "evaluated_at"}
                  and "Support Recommended" not in res.text and "Needs Attention" not in res.text)
            return (ok, res.text[:200])
        check("Students see only a gentle check-in of their own (no category, score or notes)", gentle_view)
    finally:
        try:
            if created.get("course"):
                api.delete(f"/api/courses/{created['course']}", headers=h("admin"))
            for sid in created["students"]:
                if sid:
                    rest.delete("/students", params={"id": f"eq.{sid}"}, headers=key_headers(service_key))
            print("cleaned up temporary course and students")
            for token in tokens.values():
                sign_out(url, public_key, token)
        except Exception as exc:  # cleanup problems must not hide the results
            print(f"warning: cleanup did not finish ({exc}). Delete code VER4-{tag} and the 'Verify ... {tag}' students by hand.")

    failed = [name for name, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
