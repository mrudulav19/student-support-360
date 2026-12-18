from app.config import Settings


def test_reads_comma_separated_cors_origins_from_environment(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://abc.supabase.co/")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user@host/db")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173, https://ss360.example.com")
    settings = Settings(_env_file=None)
    assert settings.cors_origins == ["http://localhost:5173", "https://ss360.example.com"]
    assert settings.jwt_issuer == "https://abc.supabase.co/auth/v1"
    assert settings.jwks_url == "https://abc.supabase.co/auth/v1/.well-known/jwks.json"
