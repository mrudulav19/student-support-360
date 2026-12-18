"""Small helpers for calling Supabase Auth and PostgREST over HTTP."""

import os
import sys

import httpx


def env(name: str, *alternatives: str, required: bool = True, default: str | None = None) -> str:
    for key in (name, *alternatives):
        value = os.environ.get(key, "").strip()
        if value:
            return value
    if required and default is None:
        sys.exit(f"Missing environment variable: {name}")
    return default or ""


def key_headers(key: str) -> dict[str, str]:
    """Headers for a Supabase API key (new sb_* keys or legacy JWT keys)."""
    headers = {"apikey": key}
    if key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {key}"
    return headers


class SupabaseAdmin:
    def __init__(self, url: str, service_key: str) -> None:
        self.client = httpx.Client(base_url=f"{url.rstrip('/')}/auth/v1", headers=key_headers(service_key), timeout=20)

    def create_user(self, email: str, password: str, full_name: str) -> dict | None:
        """Creates a confirmed user. Returns None if the email is already registered."""
        res = self.client.post(
            "/admin/users",
            json={"email": email, "password": password, "email_confirm": True, "user_metadata": {"full_name": full_name}},
        )
        if res.status_code == 422 and "already" in res.text.lower():
            return None
        res.raise_for_status()
        return res.json()

    def delete_user(self, user_id: str) -> None:
        self.client.delete(f"/admin/users/{user_id}").raise_for_status()


def password_sign_in(url: str, public_key: str, email: str, password: str) -> dict:
    res = httpx.post(
        f"{url.rstrip('/')}/auth/v1/token",
        params={"grant_type": "password"},
        headers=key_headers(public_key),
        json={"email": email, "password": password},
        timeout=20,
    )
    res.raise_for_status()
    return res.json()


def sign_out(url: str, public_key: str, access_token: str) -> int:
    res = httpx.post(
        f"{url.rstrip('/')}/auth/v1/logout",
        headers={"apikey": public_key, "Authorization": f"Bearer {access_token}"},
        timeout=20,
    )
    return res.status_code
