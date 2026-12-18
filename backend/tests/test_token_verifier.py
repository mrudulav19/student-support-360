import time
import uuid
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException

from app.auth import TokenVerifier
from app.config import Settings

SUPABASE_URL = "https://project.supabase.test"


def _settings(secret: str | None = None) -> Settings:
    return Settings(supabase_url=SUPABASE_URL, supabase_jwt_secret=secret, database_url="postgresql://unused")


def _claims(**overrides):
    now = int(time.time())
    base = {"sub": str(uuid.uuid4()), "aud": "authenticated", "iss": f"{SUPABASE_URL}/auth/v1", "iat": now, "exp": now + 600}
    return base | overrides


class FakeJWKS:
    def __init__(self, public_key):
        self.public_key = public_key

    def get_signing_key_from_jwt(self, _token):
        return SimpleNamespace(key=self.public_key)


def test_accepts_es256_token_signed_by_project_key():
    private_key = ec.generate_private_key(ec.SECP256R1())
    verifier = TokenVerifier(_settings())
    verifier._jwks_client = FakeJWKS(private_key.public_key())
    claims = _claims()
    token = jwt.encode(claims, private_key, algorithm="ES256", headers={"kid": "k1"})
    assert verifier.verify(token)["sub"] == claims["sub"]


def test_rejects_es256_token_signed_by_another_key():
    verifier = TokenVerifier(_settings())
    verifier._jwks_client = FakeJWKS(ec.generate_private_key(ec.SECP256R1()).public_key())
    token = jwt.encode(_claims(), ec.generate_private_key(ec.SECP256R1()), algorithm="ES256")
    with pytest.raises(HTTPException) as exc:
        verifier.verify(token)
    assert exc.value.status_code == 401


def test_rejects_hs256_when_no_secret_configured():
    token = jwt.encode(_claims(), "x" * 40, algorithm="HS256")
    with pytest.raises(HTTPException):
        TokenVerifier(_settings()).verify(token)


def test_rejects_unsigned_token():
    token = jwt.encode(_claims(), None, algorithm="none")
    with pytest.raises(HTTPException):
        TokenVerifier(_settings("x" * 40)).verify(token)


def test_rejects_non_uuid_subject():
    secret = "s" * 40
    token = jwt.encode(_claims(sub="not-a-uuid"), secret, algorithm="HS256")
    with pytest.raises(HTTPException):
        TokenVerifier(_settings(secret)).verify(token)
