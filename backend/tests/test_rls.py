"""Row Level Security tests, run directly against PostgreSQL as the
`authenticated` / `anon` roles exactly as Supabase executes client queries."""

import json
import uuid
from contextlib import contextmanager

import psycopg
import pytest


@contextmanager
def as_user(db_url: str, user_id):
    with psycopg.connect(db_url) as conn:
        with conn.transaction():
            conn.execute(
                "select set_config('request.jwt.claims', %s, true)",
                (json.dumps({"sub": str(user_id), "role": "authenticated"}),),
            )
            conn.execute("set local role authenticated")
            yield conn


@contextmanager
def as_anon(db_url: str):
    with psycopg.connect(db_url) as conn:
        with conn.transaction():
            conn.execute("set local role anon")
            yield conn


def emails(conn, table_sql: str) -> set[str]:
    return {r[0] for r in conn.execute(table_sql).fetchall()}


def test_anon_cannot_read_any_table(db_url, seed):
    for table in ("profiles", "students", "teachers", "courses", "enrollments"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with as_anon(db_url) as conn:
                conn.execute(f"select * from public.{table}")


def test_signup_creates_student_profile_and_ignores_role_metadata(db_url):
    uid = uuid.uuid4()
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute(
            "insert into auth.users (id, email, raw_user_meta_data) values (%s, %s, %s)",
            (uid, f"new-{uid.hex[:8]}@demo.ss360.test",
             psycopg.types.json.Jsonb({"full_name": "New Learner", "role": "admin"})),
        )
        role, name = conn.execute("select role, full_name from public.profiles where id = %s", (uid,)).fetchone()
        code = conn.execute("select student_code from public.students where profile_id = %s", (uid,)).fetchone()
    assert role == "student"
    assert name == "New Learner"
    assert code is not None and code[0].startswith("STU")


def test_student_sees_only_own_profile_and_teacher_profiles(db_url, seed):
    with as_user(db_url, seed["student1"]["id"]) as conn:
        visible = emails(conn, "select email from public.profiles")
    assert seed["student1"]["email"] in visible
    assert seed["student2"]["email"] not in visible
    assert seed["student3"]["email"] not in visible
    assert seed["admin"]["email"] not in visible
    assert seed["teacher1"]["email"] in visible  # staff directory


def test_student_sees_only_own_student_record_and_enrollments(db_url, seed):
    with as_user(db_url, seed["student1"]["id"]) as conn:
        students = conn.execute("select id from public.students").fetchall()
        enrollments = conn.execute("select student_id from public.enrollments").fetchall()
    assert [r[0] for r in students] == [seed["student1"]["student_id"]]
    assert {r[0] for r in enrollments} == {seed["student1"]["student_id"]}


def test_student_cannot_escalate_own_role(db_url, seed):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with as_user(db_url, seed["student1"]["id"]) as conn:
            conn.execute("update public.profiles set role = 'admin' where id = %s", (seed["student1"]["id"],))


def test_student_can_update_own_name_but_not_others(db_url, seed):
    with as_user(db_url, seed["student2"]["id"]) as conn:
        own = conn.execute(
            "update public.profiles set full_name = 'Sam P.' where id = %s", (seed["student2"]["id"],)
        ).rowcount
        other = conn.execute(
            "update public.profiles set full_name = 'Hacked' where id = %s", (seed["student3"]["id"],)
        ).rowcount
        conn.execute("update public.profiles set full_name = 'Sam Patel' where id = %s", (seed["student2"]["id"],))
    assert own == 1
    assert other == 0


def test_student_cannot_write_academic_tables(db_url, seed):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with as_user(db_url, seed["student1"]["id"]) as conn:
            conn.execute("insert into public.courses (code, title) values ('HACK1', 'Nope')")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with as_user(db_url, seed["student1"]["id"]) as conn:
            conn.execute(
                "insert into public.enrollments (student_id, course_id) values (%s, %s)",
                (seed["student1"]["student_id"], seed["courses"]["MA102"]),
            )
    with as_user(db_url, seed["student1"]["id"]) as conn:
        changed = conn.execute(
            "update public.students set account_status = 'graduated' where profile_id = %s",
            (seed["student1"]["id"],),
        ).rowcount
    assert changed == 0


def test_teacher_sees_only_students_in_own_courses(db_url, seed):
    with as_user(db_url, seed["teacher1"]["id"]) as conn:
        student_ids = {r[0] for r in conn.execute("select id from public.students").fetchall()}
        visible = emails(conn, "select email from public.profiles")
        enrolled_courses = {r[0] for r in conn.execute("select course_id from public.enrollments").fetchall()}
    # Other test modules may enroll more students in teacher1's courses; student3 is only ever in MA102.
    assert {seed["student1"]["student_id"], seed["student2"]["student_id"]} <= student_ids
    assert seed["student3"]["student_id"] not in student_ids
    assert seed["student3"]["email"] not in visible
    assert seed["admin"]["email"] not in visible
    assert seed["courses"]["CS101"] in enrolled_courses
    assert seed["courses"]["MA102"] not in enrolled_courses  # another teacher's course


def test_teacher_cannot_modify_other_teachers_course(db_url, seed):
    with as_user(db_url, seed["teacher1"]["id"]) as conn:
        other = conn.execute(
            "update public.courses set title = 'Taken over' where id = %s", (seed["courses"]["MA102"],)
        ).rowcount
        own = conn.execute(
            "update public.courses set title = title where id = %s", (seed["courses"]["CS101"],)
        ).rowcount
    assert other == 0
    assert own == 1


def test_teacher_cannot_change_roles(db_url, seed):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with as_user(db_url, seed["teacher1"]["id"]) as conn:
            conn.execute("update public.profiles set role = 'admin' where id = %s", (seed["teacher1"]["id"],))


def test_admin_sees_everything_and_can_assign_roles(db_url, seed):
    uid = uuid.uuid4()
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("insert into auth.users (id, email) values (%s, %s)", (uid, f"promote-{uid.hex[:8]}@demo.ss360.test"))
    with as_user(db_url, seed["admin"]["id"]) as conn:
        assert conn.execute("select count(*) from public.students").fetchone()[0] >= 3
        assert conn.execute("select count(*) from public.enrollments").fetchone()[0] >= 3
        conn.execute("update public.profiles set role = 'teacher' where id = %s", (uid,))
        teacher = conn.execute("select 1 from public.teachers where profile_id = %s", (uid,)).fetchone()
    assert teacher is not None


def test_former_teacher_loses_teacher_access(db_url, seed):
    uid = uuid.uuid4()
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("insert into auth.users (id, email) values (%s, %s)", (uid, f"demote-{uid.hex[:8]}@demo.ss360.test"))
        conn.execute("update public.profiles set role = 'teacher' where id = %s", (uid,))
        tid = conn.execute("select id from public.teachers where profile_id = %s", (uid,)).fetchone()[0]
        conn.execute("update public.courses set teacher_id = %s where code = 'MA102'", (tid,))
        conn.execute("update public.profiles set role = 'student' where id = %s", (uid,))
    try:
        with as_user(db_url, uid) as conn:
            assert conn.execute("select public.my_teacher_id()").fetchone()[0] is None
            assert conn.execute("select count(*) from public.enrollments").fetchone()[0] == 0
    finally:
        with psycopg.connect(db_url, autocommit=True) as conn:
            conn.execute(
                "update public.courses set teacher_id = %s where code = 'MA102'", (seed["teacher2"]["teacher_id"],)
            )
