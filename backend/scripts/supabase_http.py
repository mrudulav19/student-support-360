"""Small helpers for calling Supabase Auth and PostgREST over HTTP."""

import os
import sys
from pathlib import Path

import httpx
from dotenv import dotenv_values

from app.config import ENV_FILE, normalize_supabase_url


def load_env_file(path: Path = ENV_FILE) -> dict[str, str]:
    """Values from backend/.env (empty if the file does not exist)."""
    if not path.is_file():
        return {}
    return {k: v for k, v in dotenv_values(path).items() if v is not None}


def env(name: str, *alternatives: str, required: bool = True, default: str | None = None,
        env_file: Path = ENV_FILE) -> str:
    """Reads a setting. Real environment variables win over backend/.env."""
    file_values = load_env_file(env_file)
    for source in (os.environ, file_values):
        for key in (name, *alternatives):
            value = (source.get(key) or "").strip()
            if value:
                return value
    if default is not None:
        return default
    if required:
        sys.exit(f"Missing setting: {name}. Add it to {env_file} or set it as an environment variable.")
    return ""


def supabase_url(env_file: Path = ENV_FILE) -> str:
    raw = env("SUPABASE_URL", "VITE_SUPABASE_URL", env_file=env_file)
    try:
        return normalize_supabase_url(raw)
    except ValueError as exc:
        sys.exit(str(exc))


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

    def set_password(self, user_id: str, password: str) -> None:
        """Resets a user's password (and confirms their email) so demo logins always match DEMO_PASSWORD."""
        self.client.put(f"/admin/users/{user_id}", json={"password": password, "email_confirm": True}).raise_for_status()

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
    if res.status_code == 400:
        try:
            reason = res.json().get("msg") or res.json().get("error_description") or res.text
        except ValueError:
            reason = res.text
        raise SignInError(
            f"Could not sign in as {email}: {reason}. If DEMO_PASSWORD in backend/.env changed since the demo users "
            "were created, run `python -m scripts.seed_demo` again: it resets their passwords to DEMO_PASSWORD."
        )
    res.raise_for_status()
    return res.json()


class SignInError(RuntimeError):
    pass


def sign_out(url: str, public_key: str, access_token: str) -> int:
    res = httpx.post(
        f"{url.rstrip('/')}/auth/v1/logout",
        headers={"apikey": public_key, "Authorization": f"Bearer {access_token}"},
        timeout=20,
    )
    return res.status_code
