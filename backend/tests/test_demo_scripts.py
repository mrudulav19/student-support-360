import httpx
import pytest

from scripts import supabase_http


def test_sign_in_failure_explains_how_to_fix(monkeypatch):
    def fake_post(*_args, **_kwargs):
        return httpx.Response(400, json={"code": 400, "error_code": "invalid_credentials", "msg": "Invalid login credentials"})

    monkeypatch.setattr(supabase_http.httpx, "post", fake_post)
    with pytest.raises(supabase_http.SignInError) as exc:
        supabase_http.password_sign_in("https://abc.supabase.co", "sb_publishable_x", "ss360.admin@example.com", "wrong")
    message = str(exc.value)
    assert "Invalid login credentials" in message and "scripts.seed_demo" in message and "DEMO_PASSWORD" in message


def test_set_password_calls_admin_api():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"], seen["path"], seen["body"] = request.method, request.url.path, request.content
        return httpx.Response(200, json={})

    admin = supabase_http.SupabaseAdmin("https://abc.supabase.co", "sb_secret_x")
    admin.client = httpx.Client(base_url="https://abc.supabase.co/auth/v1", transport=httpx.MockTransport(handler))
    admin.set_password("user-1", "NewPass2026")
    assert seen["method"] == "PUT" and seen["path"] == "/auth/v1/admin/users/user-1"
    assert b'"password":"NewPass2026"' in seen["body"].replace(b" ", b"")
