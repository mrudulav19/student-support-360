import pytest

from app.config import Settings, normalize_supabase_url
from scripts import supabase_http


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text(
        "SUPABASE_URL=https://abc.supabase.co/rest/v1/\n"
        "SUPABASE_SECRET_KEY=sb_secret_from_file\n"
        "DEMO_PASSWORD=FromFile2026\n"
        "EMPTY_VALUE=\n"
    )
    for name in ("SUPABASE_URL", "VITE_SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEY", "DEMO_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    return path


def test_scripts_read_backend_env_file(env_file):
    assert supabase_http.env("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEY", env_file=env_file) == "sb_secret_from_file"
    assert supabase_http.env("DEMO_PASSWORD", env_file=env_file) == "FromFile2026"


def test_real_environment_variables_win_over_env_file(env_file, monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "FromShell2026")
    assert supabase_http.env("DEMO_PASSWORD", env_file=env_file) == "FromShell2026"


def test_missing_setting_names_the_env_file(env_file):
    with pytest.raises(SystemExit) as exc:
        supabase_http.env("EMPTY_VALUE", env_file=env_file)
    assert "EMPTY_VALUE" in str(exc.value) and str(env_file) in str(exc.value)
    assert supabase_http.env("API_URL", default="http://localhost:8000", env_file=env_file) == "http://localhost:8000"


def test_missing_env_file_falls_back_to_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "OnlyShell2026")
    assert supabase_http.env("DEMO_PASSWORD", env_file=tmp_path / "nope.env") == "OnlyShell2026"


def test_supabase_url_from_file_is_normalised(env_file):
    assert supabase_http.supabase_url(env_file=env_file) == "https://abc.supabase.co"


@pytest.mark.parametrize("raw", [
    "https://abc.supabase.co",
    "https://abc.supabase.co/",
    "https://abc.supabase.co/rest/v1/",
    "https://abc.supabase.co/rest/v1",
    "https://abc.supabase.co/auth/v1/",
    " https://abc.supabase.co/rest/v1/profiles?select=* ",
])
def test_normalize_supabase_url(raw):
    assert normalize_supabase_url(raw) == "https://abc.supabase.co"


@pytest.mark.parametrize("raw", ["abc.supabase.co", "https://abc.supabase.co/dashboard/project", ""])
def test_rejects_urls_that_are_not_project_urls(raw):
    with pytest.raises(ValueError, match="should look like"):
        normalize_supabase_url(raw)


def test_api_settings_accept_url_with_rest_path(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co/rest/v1/")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user@host/db")
    assert Settings(_env_file=None).jwt_issuer == "https://abc.supabase.co/auth/v1"
