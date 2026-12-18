"""Seed a Supabase project with SYNTHETIC demo users, courses and enrollments.

Usage (from backend/):
    python -m scripts.seed_demo

Needs SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_SECRET_KEY),
DATABASE_URL and DEMO_PASSWORD in the environment or backend/.env.
Safe to re-run: existing users and rows are reused.
"""

import re
import sys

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
    for handle, name in people:
        created = admin_api.create_user(email(handle), password, name)
        print(("created " if created else "exists  ") + email(handle))

    with psycopg.connect(settings.database_url, prepare_threshold=None) as conn:
        def profile_id(handle: str):
            row = conn.execute("select id from public.profiles where email = %s", (email(handle),)).fetchone()
            if row is None:
                sys.exit(f"No profile for {email(handle)}. Did the migration (handle_new_user trigger) run?")
            return row[0]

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
                "update public.students set department = %s, semester = %s, enrollment_year = %s"
                " where profile_id = %s returning id",
                (department, semester, year, profile_id(handle)),
            ).fetchone()[0]
        for code, title, department, semester, credits, teacher_index in COURSES:
            course_id = conn.execute(
                """
                insert into public.courses (code, title, department, semester, credits, teacher_id)
                values (%s, %s, %s, %s, %s, %s)
                on conflict (code) do update set title = excluded.title, teacher_id = excluded.teacher_id
                returning id
                """,
                (code, title, department, semester, credits, teacher_ids[teacher_index]),
            ).fetchone()[0]
            for handle in ENROLLMENTS[code]:
                conn.execute(
                    "insert into public.enrollments (student_id, course_id) values (%s, %s)"
                    " on conflict (student_id, course_id) do nothing",
                    (student_ids[handle], course_id),
                )
    print("\nDemo data ready. Sign in with any of these (password = DEMO_PASSWORD):")
    print(f"  Administrator: {email(ADMIN[0])}")
    print(f"  Teacher:       {email(TEACHERS[0][0])}")
    print(f"  Student:       {email(STUDENTS[0][0])}")


if __name__ == "__main__":
    main()
