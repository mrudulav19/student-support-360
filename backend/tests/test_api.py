import uuid

import psycopg

from tests.conftest import make_token, new_session


def test_health_reports_database(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "ok"}


def test_protected_endpoint_requires_token(client):
    assert client.get("/api/me").status_code == 401


def test_rejects_invalid_expired_and_foreign_tokens(client, seed):
    uid = seed["student1"]["id"]
    bad = [
        "not-a-jwt",
        make_token(uid, exp_offset=-60),
        make_token(uid, audience="anon"),
        make_token(uid, secret="a-different-secret-of-sufficient-length!!"),
        make_token(uid, issuer="https://evil.example/auth/v1"),
    ]
    for token in bad:
        res = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 401, token


def test_each_role_gets_its_own_profile(client, auth_header):
    for name, role in (("admin", "admin"), ("teacher1", "teacher"), ("student1", "student")):
        res = client.get("/api/me", headers=auth_header(name))
        assert res.status_code == 200
        body = res.json()
        assert body["role"] == role
        assert (body["student"] is not None) == (role == "student")
        assert (body["teacher"] is not None) == (role == "teacher")


def test_students_and_teachers_cannot_use_admin_routes(client, auth_header):
    for name in ("student1", "teacher1"):
        for method, path in (("get", "/api/admin/users"), ("get", "/api/admin/stats")):
            assert getattr(client, method)(path, headers=auth_header(name)).status_code == 403
    res = client.patch(
        f"/api/admin/users/{uuid.uuid4()}/role", json={"role": "admin"}, headers=auth_header("student1")
    )
    assert res.status_code == 403


def test_students_cannot_use_teacher_routes_and_vice_versa(client, auth_header):
    assert client.get("/api/teacher/courses", headers=auth_header("student1")).status_code == 403
    assert client.get("/api/student/courses", headers=auth_header("teacher1")).status_code == 403


def test_admin_stats_and_user_list(client, auth_header, seed):
    stats = client.get("/api/admin/stats", headers=auth_header("admin")).json()
    assert stats["admins"] >= 1 and stats["teachers"] >= 2 and stats["students"] >= 3
    assert stats["courses"] == 2
    users = client.get("/api/admin/users", params={"role": "teacher"}, headers=auth_header("admin")).json()
    assert {u["email"] for u in users} >= {seed["teacher1"]["email"], seed["teacher2"]["email"]}
    assert all(u["role"] == "teacher" for u in users)
    found = client.get("/api/admin/users", params={"search": "morgan"}, headers=auth_header("admin")).json()
    assert [u["email"] for u in found] == [seed["student1"]["email"]]


def test_admin_role_change_rules(client, auth_header, seed, db_url, token_for):
    uid = uuid.uuid4()
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("insert into auth.users (id, email) values (%s, %s)", (uid, f"api-{uid.hex[:8]}@demo.ss360.test"))
    res = client.patch(f"/api/admin/users/{uid}/role", json={"role": "teacher"}, headers=auth_header("admin"))
    assert res.status_code == 200 and res.json()["role"] == "teacher"
    me = client.get("/api/me", headers={"Authorization": f"Bearer {token_for(uid)}"}).json()
    assert me["role"] == "teacher" and me["teacher"] is not None
    own = client.patch(
        f"/api/admin/users/{seed['admin']['id']}/role", json={"role": "student"}, headers=auth_header("admin")
    )
    assert own.status_code == 400
    invalid = client.patch(f"/api/admin/users/{uid}/role", json={"role": "superuser"}, headers=auth_header("admin"))
    assert invalid.status_code == 422
    missing = client.patch(f"/api/admin/users/{uuid.uuid4()}/role", json={"role": "student"}, headers=auth_header("admin"))
    assert missing.status_code == 404


def test_teacher_sees_own_courses_and_rosters_only(client, auth_header, seed):
    courses = client.get("/api/teacher/courses", headers=auth_header("teacher1")).json()
    assert [(c["code"], c["enrolled_count"]) for c in courses] == [("CS101", 2)]
    roster = client.get(f"/api/teacher/courses/{seed['courses']['CS101']}/students", headers=auth_header("teacher1"))
    assert {s["email"] for s in roster.json()} == {seed["student1"]["email"], seed["student2"]["email"]}
    other = client.get(f"/api/teacher/courses/{seed['courses']['MA102']}/students", headers=auth_header("teacher1"))
    assert other.status_code == 404


def test_student_sees_own_courses_with_teacher(client, auth_header):
    courses = client.get("/api/student/courses", headers=auth_header("student3")).json()
    assert [(c["code"], c["teacher_name"]) for c in courses] == [("MA102", "Jordan Okafor")]


def test_update_me_validation(client, auth_header):
    headers = auth_header("student1")
    assert client.patch("/api/me", json={"full_name": "   "}, headers=headers).status_code == 422
    assert client.patch("/api/me", json={"full_name": "x" * 121}, headers=headers).status_code == 422
    assert client.patch("/api/me", json={"full_name": "Alex", "role": "admin"}, headers=headers).status_code == 422
    res = client.patch("/api/me", json={"full_name": "  Alex Morgan  "}, headers=headers)
    assert res.status_code == 200
    assert res.json()["full_name"] == "Alex Morgan" and res.json()["role"] == "student"


def test_token_is_rejected_after_sign_out(client, seed, db_url):
    uid = seed["student2"]["id"]
    session_id = new_session(db_url, uid)
    headers = {"Authorization": f"Bearer {make_token(uid, session_id=session_id)}"}
    assert client.get("/api/me", headers=headers).status_code == 200
    with psycopg.connect(db_url, autocommit=True) as conn:  # what Supabase does on sign-out
        conn.execute("delete from auth.sessions where id = %s", (session_id,))
    res = client.get("/api/me", headers=headers)
    assert res.status_code == 401
    assert "session has ended" in res.json()["detail"]


def test_token_without_live_session_is_rejected(client, seed):
    token = make_token(seed["student1"]["id"])  # random, never-created session id
    assert client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
