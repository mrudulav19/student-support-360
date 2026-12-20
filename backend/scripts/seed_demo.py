"""Seed a Supabase project with SYNTHETIC demo users, courses and enrollments.

Usage (from backend/):
    python -m scripts.seed_demo

Needs SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_SECRET_KEY),
DATABASE_URL and DEMO_PASSWORD in the environment or backend/.env.
Safe to re-run: existing users and rows are reused.
"""

import random
import re
import sys
from datetime import date, datetime, time, timedelta, timezone

import psycopg

from app.config import Settings
from scripts.supabase_http import SupabaseAdmin, env

DOMAIN = "example.com"  # reserved for documentation (RFC 2606): never a real person

ADMIN = ("ss360.admin", "Avery Admin")
TEACHERS = [
    ("ss360.t.rivera", "Taylor Rivera", "Computer Science", "Senior Lecturer"),
    ("ss360.j.okafor", "Jordan Okafor", "Mathematics", "Assistant Professor"),
]
STUDENTS = [
    ("ss360.alex.morgan", "Alex Morgan", "Computer Science", 3, 2025),
    ("ss360.sam.patel", "Sam Patel", "Computer Science", 3, 2025),
    ("ss360.riley.chen", "Riley Chen", "Computer Science", 1, 2026),
    ("ss360.priya.nair", "Priya Nair", "Mathematics", 3, 2025),
    ("ss360.diego.alvarez", "Diego Alvarez", "Mathematics", 1, 2026),
    ("ss360.mei.tanaka", "Mei Tanaka", "Computer Science", 5, 2024),
]
PROGRAMS = {"Computer Science": "B.Tech Computer Science", "Mathematics": "B.Sc Mathematics"}

# How each synthetic student tends to perform (attendance rate, typical score %, chance of missing work).
# Alex is deliberately struggling so later milestones have someone to flag.
PROFILES = {
    "ss360.alex.morgan": (0.62, 52, 0.45),
    "ss360.sam.patel": (0.95, 84, 0.0),
    "ss360.riley.chen": (0.88, 71, 0.1),
    "ss360.priya.nair": (0.92, 78, 0.05),
    "ss360.diego.alvarez": (0.75, 60, 0.25),
    "ss360.mei.tanaka": (0.97, 90, 0.0),
}
TERM = ("Odd Semester 2026-27", date(2026, 7, 15), date(2026, 12, 31))
COURSES = [
    # code, title, department, semester, credits, teacher index
    ("CS101", "Introduction to Programming", "Computer Science", 1, 4, 0),
    ("CS201", "Data Structures", "Computer Science", 3, 4, 0),
    ("MA102", "Discrete Mathematics", "Mathematics", 1, 3, 1),
    ("MA201", "Linear Algebra", "Mathematics", 3, 3, 1),
]
ENROLLMENTS = {
    "CS101": ["ss360.riley.chen", "ss360.diego.alvarez"],
    "CS201": ["ss360.alex.morgan", "ss360.sam.patel", "ss360.mei.tanaka"],
    "MA102": ["ss360.riley.chen", "ss360.diego.alvarez"],
    "MA201": ["ss360.alex.morgan", "ss360.sam.patel", "ss360.priya.nair"],
}


def email(handle: str) -> str:
    return f"{handle}@{DOMAIN}"


def main() -> None:
    settings = Settings()  # type: ignore[call-arg]
    service_key = env("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEY")
    password = env("DEMO_PASSWORD")
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        sys.exit("DEMO_PASSWORD must be at least 8 characters with letters and numbers")

    admin_api = SupabaseAdmin(settings.supabase_url, service_key)
    people = [(ADMIN[0], ADMIN[1])] + [(t[0], t[1]) for t in TEACHERS] + [(s[0], s[1]) for s in STUDENTS]
    existing = []
    for handle, name in people:
        created = admin_api.create_user(email(handle), password, name)
        if created:
            print("created  " + email(handle))
        else:
            existing.append(handle)

    with psycopg.connect(settings.database_url, prepare_threshold=None) as conn:
        def profile_id(handle: str):
            row = conn.execute("select id from public.profiles where email = %s", (email(handle),)).fetchone()
            if row is None:
                sys.exit(f"No profile for {email(handle)}. Did the migration (handle_new_user trigger) run?")
            return row[0]

        # Existing demo users get their password reset, so it always matches DEMO_PASSWORD.
        for handle in existing:
            admin_api.set_password(str(profile_id(handle)), password)
            print("exists   " + email(handle) + " (password reset to DEMO_PASSWORD)")

        conn.execute("update public.profiles set role = 'admin' where id = %s", (profile_id(ADMIN[0]),))
        teacher_ids = []
        for handle, _, department, designation in TEACHERS:
            pid = profile_id(handle)
            conn.execute("update public.profiles set role = 'teacher' where id = %s", (pid,))
            teacher_ids.append(
                conn.execute(
                    "update public.teachers set department = %s, designation = %s where profile_id = %s returning id",
                    (department, designation, pid),
                ).fetchone()[0]
            )
        student_ids = {}
        for handle, _, department, semester, year in STUDENTS:
            student_ids[handle] = conn.execute(
                "update public.students set department = %s, semester = %s, enrollment_year = %s, program = %s"
                " where profile_id = %s returning id",
                (department, semester, year, PROGRAMS[department], profile_id(handle)),
            ).fetchone()[0]
        term_id = conn.execute(
            "insert into public.academic_terms (name, start_date, end_date, status) values (%s, %s, %s, 'active')"
            " on conflict (name) do update set start_date = excluded.start_date returning id",
            TERM,
        ).fetchone()[0]
        course_ids = {}
        for code, title, department, semester, credits, teacher_index in COURSES:
            course_id = conn.execute(
                """
                insert into public.courses (code, title, department, semester, credits, teacher_id, term_id)
                values (%s, %s, %s, %s, %s, %s, %s)
                on conflict (code) do update set title = excluded.title, teacher_id = excluded.teacher_id,
                  term_id = excluded.term_id
                returning id
                """,
                (code, title, department, semester, credits, teacher_ids[teacher_index], term_id),
            ).fetchone()[0]
            course_ids[code] = course_id
            for handle in ENROLLMENTS[code]:
                conn.execute(
                    "insert into public.enrollments (student_id, course_id) values (%s, %s)"
                    " on conflict (student_id, course_id) do nothing",
                    (student_ids[handle], course_id),
                )
        seed_academic_records(conn, course_ids, student_ids)
    print("\nDemo data ready. Sign in with any of these (password = DEMO_PASSWORD):")
    print(f"  Administrator: {email(ADMIN[0])}")
    print(f"  Teacher:       {email(TEACHERS[0][0])}")
    print(f"  Student:       {email(STUDENTS[0][0])}")


def seed_academic_records(conn, course_ids: dict, student_ids: dict) -> None:
    """Assignments, submissions, attendance and exam results for the last few weeks.

    Skips any course that already has assignments, so re-running never duplicates records.
    """
    rng = random.Random(360)
    today = date.today()
    now = datetime.now(timezone.utc)
    for code, course_id in course_ids.items():
        if conn.execute("select 1 from public.assignments where course_id = %s", (course_id,)).fetchone():
            print(f"records exist {code}")
            continue
        enrolled = ENROLLMENTS[code]
        # Four assignments: three past deadlines, one upcoming.
        for number, days_ago in enumerate((24, 14, 5, -6), start=1):
            due = datetime.combine(today - timedelta(days=days_ago), time(17, 0), tzinfo=timezone.utc)
            assignment_id = conn.execute(
                "insert into public.assignments (course_id, title, description, max_marks, due_at)"
                " values (%s, %s, %s, 20, %s) returning id",
                (course_id, f"{code} Assignment {number}", "Synthetic demo assignment.", due),
            ).fetchone()[0]
            if due > now:
                continue
            for handle in enrolled:
                attendance_rate, score, miss_chance = PROFILES[handle]
                if rng.random() < miss_chance:
                    continue  # never submitted: a missing assignment
                late = rng.random() < miss_chance
                submitted_at = due + (timedelta(days=rng.randint(1, 3)) if late else -timedelta(hours=rng.randint(2, 48)))
                marks = max(0, min(20, round(rng.gauss(score, 8) / 5)))
                conn.execute(
                    "insert into public.assignment_submissions"
                    " (assignment_id, student_id, status, submitted_at, marks_obtained, teacher_comments)"
                    " values (%s, %s, 'graded', %s, %s, %s)",
                    (assignment_id, student_ids[handle], submitted_at, marks,
                     "Well done." if marks >= 15 else "Review the feedback and ask for help if needed."),
                )
        # Attendance on weekdays over the last four weeks.
        for days_ago in range(28, 0, -1):
            day = today - timedelta(days=days_ago)
            if day.weekday() >= 5:
                continue
            for handle in enrolled:
                attendance_rate = PROFILES[handle][0]
                roll = rng.random()
                status = "present" if roll < attendance_rate else ("leave" if roll < attendance_rate + 0.05 else "absent")
                conn.execute(
                    "insert into public.attendance_records (course_id, student_id, date, status)"
                    " values (%s, %s, %s, %s) on conflict do nothing",
                    (course_id, student_ids[handle], day, status),
                )
        # Two examinations with results.
        for name, days_ago in (("Unit Test 1", 21), ("Mid-term Examination", 7)):
            exam_id = conn.execute(
                "insert into public.exams (course_id, name, max_marks, exam_date) values (%s, %s, 50, %s) returning id",
                (course_id, name, today - timedelta(days=days_ago)),
            ).fetchone()[0]
            for handle in enrolled:
                score = PROFILES[handle][1] - (8 if name.startswith("Mid") and handle == "ss360.alex.morgan" else 0)
                marks = max(0, min(50, round(rng.gauss(score, 7) / 2)))
                conn.execute(
                    "insert into public.exam_results (exam_id, student_id, marks_obtained, remarks) values (%s, %s, %s, %s)",
                    (exam_id, student_ids[handle], marks, "Good progress." if marks >= 35 else "Let's review this together."),
                )
        print(f"records added {code}")


if __name__ == "__main__":
    main()
