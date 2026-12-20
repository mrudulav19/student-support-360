"""Milestone 1 completion tests against a LIVE Supabase project and running API.

Usage (from backend/, with the API running on API_URL):
    python -m scripts.verify_milestone1

Needs SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY (or SUPABASE_ANON_KEY),
SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_SECRET_KEY), DEMO_PASSWORD, and
optionally API_URL (default http://localhost:8000). Run seed_demo first.
Creates one temporary synthetic user and deletes it at the end.
"""

import secrets
import sys
from collections.abc import Callable

import httpx

from scripts.seed_demo import ADMIN, email
from scripts.supabase_http import SupabaseAdmin, env, key_headers, password_sign_in, sign_out, supabase_url

results: list[tuple[str, bool, str]] = []

TIMEOUT = httpx.Timeout(30.0, connect=10.0)


class RetryingClient(httpx.Client):
    """Retries a request once after a network error (timeout, dropped connection).

    The error message names the request, so a failure shows which service hung.
    """

    def request(self, method, url, *args, **kwargs):  # type: ignore[override]
        try:
            return super().request(method, url, *args, **kwargs)
        except httpx.TransportError:
            pass
        try:
            return super().request(method, url, *args, **kwargs)
        except httpx.TransportError as exc:
            raise RuntimeError(f"{method} {self.build_request(method, url).url} failed twice: {type(exc).__name__} {exc}") from exc


def check(name: str, fn: Callable[[], object]) -> None:
    try:
        outcome = fn()
        ok, detail = (outcome if isinstance(outcome, tuple) else (bool(outcome), ""))
    except Exception as exc:  # report and keep going
        ok, detail = False, f"{type(exc).__name__}: {exc}"
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  — ' + detail if detail and not ok else ''}")


def main() -> None:
    url = supabase_url()
    public_key = env("SUPABASE_PUBLISHABLE_KEY", "SUPABASE_ANON_KEY", "VITE_SUPABASE_PUBLISHABLE_KEY")
    service_key = env("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEY")
    password = env("DEMO_PASSWORD")
    api = RetryingClient(base_url=env("API_URL", default="http://localhost:8000").rstrip("/"), timeout=TIMEOUT)
    rest = RetryingClient(base_url=f"{url}/rest/v1", timeout=TIMEOUT)
    admin_api = SupabaseAdmin(url, service_key)

    def bearer(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    def rest_as(token: str | None) -> dict[str, str]:
        headers = key_headers(public_key)
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    temp_email = f"ss360.verify.{secrets.token_hex(4)}@example.com"
    temp_password = f"Verify{secrets.token_hex(6)}9"
    temp_user = None
    try:
        check("API is up and connected to the database",
              lambda: api.get("/api/health").json() == {"status": "ok", "database": "ok"})

        def register():
            nonlocal temp_user
            temp_user = admin_api.create_user(temp_email, temp_password, "Verification Student")
            return temp_user is not None
        check("User can register (auth user + profile created)", register)

        session = password_sign_in(url, public_key, temp_email, temp_password)
        token = session["access_token"]
        check("User can log in", lambda: bool(token))

        me = api.get("/api/me", headers=bearer(token)).json()
        check("New account is a student and sees the student dashboard data",
              lambda: (me.get("role") == "student" and me.get("student") is not None, str(me)))
        check("Protected API rejects requests without a session",
              lambda: api.get("/api/me").status_code == 401)
        check("Students cannot access administrator routes",
              lambda: [api.get(p, headers=bearer(token)).status_code for p in ("/api/admin/users", "/api/admin/stats")] == [403, 403])
        check("Students cannot access teacher routes",
              lambda: api.get("/api/teacher/courses", headers=bearer(token)).status_code == 403)

        # Row Level Security, exercised through Supabase's own REST API.
        def student_profiles_scoped():
            rows = rest.get("/profiles", params={"select": "email,role"}, headers=rest_as(token)).json()
            others = [r for r in rows if r["email"] != temp_email and r["role"] != "teacher"]
            return (not others, f"saw other non-teacher profiles: {others}")
        check("RLS: student reads only own profile (plus staff directory)", student_profiles_scoped)
        check("RLS: student reads only own student record",
              lambda: len(rest.get("/students", params={"select": "id"}, headers=rest_as(token)).json()) == 1)

        def escalation_refused():
            res = rest.patch("/profiles", params={"id": f"eq.{temp_user['id']}"}, json={"role": "admin"},
                             headers=rest_as(token) | {"Prefer": "return=minimal"})
            return (res.status_code >= 400, f"HTTP {res.status_code}: {res.text[:160]}")
        check("RLS: student cannot make themselves an administrator (request refused)", escalation_refused)
        check("RLS: role is still student after the attempt",
              lambda: api.get("/api/me", headers=bearer(token)).json()["role"] == "student")

        def anon_blocked():
            res = rest.get("/profiles", params={"select": "id"}, headers=rest_as(None))
            return (res.status_code in (401, 403) or res.json() == [], f"HTTP {res.status_code}: {res.text[:120]}")
        check("RLS: anonymous visitors cannot read profiles", anon_blocked)

        admin_session = password_sign_in(url, public_key, email(ADMIN[0]), password)
        admin_token = admin_session["access_token"]
        check("Administrator sees the admin dashboard data",
              lambda: api.get("/api/admin/stats", headers=bearer(admin_token)).status_code == 200)
        check("Administrator can promote the account to teacher",
              lambda: api.patch(f"/api/admin/users/{temp_user['id']}/role", json={"role": "teacher"},
                                headers=bearer(admin_token)).json().get("role") == "teacher")
        check("Teacher account now gets the teacher dashboard and not the admin one",
              lambda: (api.get("/api/me", headers=bearer(token)).json()["role"] == "teacher"
                       and api.get("/api/teacher/courses", headers=bearer(token)).status_code == 200
                       and api.get("/api/admin/stats", headers=bearer(token)).status_code == 403))

        check("User can log out", lambda: sign_out(url, public_key, token) in (200, 204))
        check("Signed-out token is rejected by the API",
              lambda: api.get("/api/me", headers=bearer(token)).status_code == 401)
        sign_out(url, public_key, admin_token)
    finally:
        if temp_user:
            admin_api.delete_user(temp_user["id"])
            print(f"cleaned up {temp_email}")

    failed = [name for name, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
