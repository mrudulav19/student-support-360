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
    # Struggling students, so dashboards and the early-warning engine have realistic cases.
    ("ss360.noah.fischer", "Noah Fischer", "Computer Science", 3, 2025),
    ("ss360.aisha.khan", "Aisha Khan", "Mathematics", 3, 2025),
    ("ss360.leo.martins", "Leo Martins", "Computer Science", 1, 2026),
    ("ss360.zara.ahmed", "Zara Ahmed", "Mathematics", 1, 2026),
    ("ss360.omar.haddad", "Omar Haddad", "Computer Science", 3, 2025),
]
PROGRAMS = {"Computer Science": "B.Tech Computer Science", "Mathematics": "B.Sc Mathematics"}

# How each synthetic student tends to perform:
#   (attendance rate, typical score %, chance of missing work, decline)
# "decline" lowers attendance and scores over the weeks, so trend charts show a slide.
PROFILES = {
    "ss360.alex.morgan": (0.58, 52, 0.45, 0.15),  # low attendance, low marks, missing work, slipping
    "ss360.sam.patel": (0.95, 84, 0.0, 0.0),
    "ss360.riley.chen": (0.88, 71, 0.1, 0.0),
    "ss360.priya.nair": (0.92, 78, 0.05, 0.0),
    "ss360.diego.alvarez": (0.75, 60, 0.25, 0.0),
    "ss360.mei.tanaka": (0.97, 90, 0.0, 0.0),
    "ss360.noah.fischer": (0.50, 58, 0.30, 0.0),  # very low attendance
    "ss360.aisha.khan": (0.90, 36, 0.10, 0.0),    # attends, but failing marks
    "ss360.leo.martins": (0.70, 48, 0.65, 0.0),   # most work missing or late
    "ss360.zara.ahmed": (0.95, 82, 0.05, 0.6),    # started well, declining fast
    "ss360.omar.haddad": (0.68, 44, 0.40, 0.3),   # several problems at once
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
    "CS101": ["ss360.riley.chen", "ss360.diego.alvarez", "ss360.leo.martins", "ss360.zara.ahmed"],
    "CS201": ["ss360.alex.morgan", "ss360.sam.patel", "ss360.mei.tanaka", "ss360.noah.fischer", "ss360.omar.haddad"],
    "MA102": ["ss360.riley.chen", "ss360.diego.alvarez", "ss360.leo.martins", "ss360.zara.ahmed"],
    "MA201": ["ss360.alex.morgan", "ss360.sam.patel", "ss360.priya.nair", "ss360.aisha.khan", "ss360.omar.haddad"],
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


ASSIGNMENT_DAYS_AGO = (24, 14, 5, -6)  # three past deadlines, one upcoming
EXAMS = (("Unit Test 1", 21), ("Mid-term Examination", 7))


def seed_academic_records(conn, course_ids: dict, student_ids: dict) -> None:
    """Assignments, submissions, attendance and exam results for the last few weeks.

    Safe to re-run: a course's assignments and exams are created once, and a student's
    records are only generated for courses where they have no attendance yet. So new
    demo students get records in existing courses without touching anyone else's.
    """
    today = date.today()
    now = datetime.now(timezone.utc)
    for code, course_id in course_ids.items():
        assignments = conn.execute(
            "select id, due_at from public.assignments where course_id = %s order by due_at", (course_id,)
        ).fetchall()
        if not assignments:
            for number, days_ago in enumerate(ASSIGNMENT_DAYS_AGO, start=1):
                due = datetime.combine(today - timedelta(days=days_ago), time(17, 0), tzinfo=timezone.utc)
                conn.execute(
                    "insert into public.assignments (course_id, title, description, max_marks, due_at)"
                    " values (%s, %s, %s, 20, %s)",
                    (course_id, f"{code} Assignment {number}", "Synthetic demo assignment.", due),
                )
        elif all(due <= now for _, due in assignments):
            # Keep one upcoming deadline so the dashboards have something to show.
            due = datetime.combine(today + timedelta(days=7), time(17, 0), tzinfo=timezone.utc)
            conn.execute(
                "insert into public.assignments (course_id, title, description, max_marks, due_at)"
                " values (%s, %s, %s, 20, %s)",
                (course_id, f"{code} Assignment {len(assignments) + 1}", "Synthetic demo assignment.", due),
            )
        assignments = conn.execute(
            "select id, due_at from public.assignments where course_id = %s order by due_at", (course_id,)
        ).fetchall()
        exams = conn.execute(
            "select id, exam_date from public.exams where course_id = %s order by exam_date", (course_id,)
        ).fetchall()
        if not exams:
            for name, days_ago in EXAMS:
                conn.execute(
                    "insert into public.exams (course_id, name, max_marks, exam_date) values (%s, %s, 50, %s)",
                    (course_id, name, today - timedelta(days=days_ago)),
                )
            exams = conn.execute(
                "select id, exam_date from public.exams where course_id = %s order by exam_date", (course_id,)
            ).fetchall()

        added = []
        for handle in ENROLLMENTS[code]:
            sid = student_ids[handle]
            if conn.execute(
                "select 1 from public.attendance_records where course_id = %s and student_id = %s", (course_id, sid)
            ).fetchone():
                continue
            seed_student_records(conn, random.Random(f"{code}:{handle}"), course_id, sid, PROFILES[handle],
                                 assignments, exams, today, now)
            added.append(handle.removeprefix("ss360."))
        print(f"records {code}: " + (f"added for {', '.join(added)}" if added else "already present"))


def seed_student_records(conn, rng, course_id, sid, profile, assignments, exams, today, now) -> None:
    attendance_rate, score, miss_chance, decline = profile
    start = today - timedelta(days=28)

    def progress(day: date) -> float:
        """0 at the start of the seeded period, 1 today: how far a decline has gone."""
        return min(1.0, max(0.0, (day - start).days / 28))

    past = [(aid, due) for aid, due in assignments if due <= now]
    for aid, due in past:
        p = progress(due.date())
        if rng.random() < miss_chance + decline * p * 0.5:
            continue  # never submitted: a missing assignment
        late = rng.random() < miss_chance
        submitted_at = due + (timedelta(days=rng.randint(1, 3)) if late else -timedelta(hours=rng.randint(2, 48)))
        typical = score - decline * p * 45
        marks = max(0, min(20, round(rng.gauss(typical, 8) / 5)))
        conn.execute(
            "insert into public.assignment_submissions"
            " (assignment_id, student_id, status, submitted_at, marks_obtained, teacher_comments)"
            " values (%s, %s, 'graded', %s, %s, %s) on conflict do nothing",
            (aid, sid, submitted_at, marks,
             "Well done." if marks >= 15 else "Review the feedback and ask for help if needed."),
        )
    # Attendance on weekdays over the last four weeks.
    for days_ago in range(28, 0, -1):
        day = today - timedelta(days=days_ago)
        if day.weekday() >= 5:
            continue
        rate = attendance_rate - decline * progress(day) * 0.5
        roll = rng.random()
        status = "present" if roll < rate else ("leave" if roll < rate + 0.04 else "absent")
        conn.execute(
            "insert into public.attendance_records (course_id, student_id, date, status)"
            " values (%s, %s, %s, %s) on conflict do nothing",
            (course_id, sid, day, status),
        )
    for eid, exam_date in exams:
        if exam_date > today:
            continue
        typical = score - decline * progress(exam_date) * 45
        marks = max(0, min(50, round(rng.gauss(typical, 7) / 2)))
        conn.execute(
            "insert into public.exam_results (exam_id, student_id, marks_obtained, remarks)"
            " values (%s, %s, %s, %s) on conflict do nothing",
            (eid, sid, marks, "Good progress." if marks >= 35 else "Let's review this together."),
        )


if __name__ == "__main__":
    main()
