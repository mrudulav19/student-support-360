"""Test fixtures.

Tests run against a real PostgreSQL server. The Supabase pieces the schema relies
on (auth.users, auth.uid(), the anon/authenticated roles) are recreated by
supabase/tests/supabase_stub.sql, then the real migrations are applied.

Set TEST_DATABASE_ADMIN_URL to a superuser connection string, for example
postgresql://postgres@127.0.0.1:54329/postgres
"""

import os
import time
import uuid
from pathlib import Path

import jwt
import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

from app.config import Settings
from app.db import Database
from app.main import create_app

ROOT = Path(__file__).resolve().parents[2]
STUB = ROOT / "supabase" / "tests" / "supabase_stub.sql"
MIGRATIONS = sorted((ROOT / "supabase" / "migrations").glob("*.sql"))

ADMIN_URL = os.environ.get("TEST_DATABASE_ADMIN_URL", "postgresql://postgres@127.0.0.1:54329/postgres")
TEST_DB = "ss360_test"
SUPABASE_URL = "http://supabase.test"
JWT_SECRET = "test-secret-that-is-long-enough-for-hs256-signing"

USERS = {
    "admin": ("admin@demo.ss360.test", "Avery Admin", "admin"),
    "teacher1": ("t.rivera@demo.ss360.test", "Taylor Rivera", "teacher"),
    "teacher2": ("j.okafor@demo.ss360.test", "Jordan Okafor", "teacher"),
    "student1": ("alex.morgan@demo.ss360.test", "Alex Morgan", "student"),
    "student2": ("sam.patel@demo.ss360.test", "Sam Patel", "student"),
    "student3": ("riley.chen@demo.ss360.test", "Riley Chen", "student"),
}


def _db_url(name: str) -> str:
    return psycopg.conninfo.make_conninfo(ADMIN_URL, dbname=name)


@pytest.fixture(scope="session")
def db_url() -> str:
    with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
        conn.execute(sql.SQL("drop database if exists {} with (force)").format(sql.Identifier(TEST_DB)))
        conn.execute(sql.SQL("create database {}").format(sql.Identifier(TEST_DB)))
    url = _db_url(TEST_DB)
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(STUB.read_text())
        for migration in MIGRATIONS:
            conn.execute(migration.read_text())
    return url


@pytest.fixture(scope="session")
def seed(db_url: str) -> dict:
    """Synthetic users, courses and enrollments. Returns ids keyed by name."""
    ids: dict[str, dict] = {}
    with psycopg.connect(db_url, autocommit=True) as conn:
        for key, (email, name, role) in USERS.items():
            uid = uuid.uuid4()
            conn.execute(
                "insert into auth.users (id, email, raw_user_meta_data) values (%s, %s, %s)",
                (uid, email, psycopg.types.json.Jsonb({"full_name": name})),
            )
            if role != "student":
                conn.execute("update public.profiles set role = %s where id = %s", (role, uid))
            ids[key] = {"id": uid, "email": email, "role": role}
        for key, info in ids.items():
            if info["role"] == "teacher":
                info["teacher_id"] = conn.execute(
                    "select id from public.teachers where profile_id = %s", (info["id"],)
                ).fetchone()[0]
            if info["role"] == "student":
                info["student_id"] = conn.execute(
                    "select id from public.students where profile_id = %s", (info["id"],)
                ).fetchone()[0]
        c1 = conn.execute(
            "insert into public.courses (code, title, department, semester, teacher_id)"
            " values ('CS101', 'Introduction to Programming', 'Computer Science', 1, %s) returning id",
            (ids["teacher1"]["teacher_id"],),
        ).fetchone()[0]
        c2 = conn.execute(
            "insert into public.courses (code, title, department, semester, teacher_id)"
            " values ('MA102', 'Discrete Mathematics', 'Mathematics', 1, %s) returning id",
            (ids["teacher2"]["teacher_id"],),
        ).fetchone()[0]
        for student, course in (("student1", c1), ("student2", c1), ("student3", c2)):
            conn.execute(
                "insert into public.enrollments (student_id, course_id) values (%s, %s)",
                (ids[student]["student_id"], course),
            )
        ids["courses"] = {"CS101": c1, "MA102": c2}
    return ids


def new_session(db_url: str, user_id) -> uuid.UUID:
    """Create a Supabase Auth session row, as signing in does."""
    with psycopg.connect(db_url, autocommit=True) as conn:
        return conn.execute(
            "insert into auth.sessions (user_id) values (%s) returning id", (user_id,)
        ).fetchone()[0]


def make_token(user_id, *, session_id=None, exp_offset: int = 3600, audience: str = "authenticated",
               secret: str = JWT_SECRET, issuer: str = f"{SUPABASE_URL}/auth/v1") -> str:
    now = int(time.time())
    payload = {
        "sub": str(user_id),
        "session_id": str(session_id or uuid.uuid4()),
        "aud": audience,
        "iss": issuer,
        "role": "authenticated",
        "iat": now,
        "exp": now + exp_offset,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


@pytest.fixture(scope="session")
def client(db_url: str, seed: dict):
    settings = Settings(
        supabase_url=SUPABASE_URL,
        supabase_jwt_secret=JWT_SECRET,
        database_url=db_url,
        cors_origins=["http://localhost:5173"],
    )
    app = create_app(settings=settings, db=Database(db_url, max_size=4))
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def token_for(db_url: str):
    """Signs in a user id: creates a live session and returns its access token."""

    def _token(user_id) -> str:
        return make_token(user_id, session_id=new_session(db_url, user_id))

    return _token


@pytest.fixture
def auth_header(seed: dict, token_for):
    def _header(name: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token_for(seed[name]['id'])}"}

    return _header
