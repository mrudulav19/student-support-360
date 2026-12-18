from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings
from app.db import Database
from app.schemas import Role

ASYMMETRIC_ALGORITHMS = {"RS256", "ES256", "EdDSA"}

bearer_scheme = HTTPBearer(auto_error=False)


class TokenVerifier:
    """Verifies Supabase access tokens.

    Supports Supabase's asymmetric signing keys (via the project's JWKS endpoint)
    and the legacy shared HS256 secret.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._jwks_client: jwt.PyJWKClient | None = None

    @property
    def jwks_client(self) -> jwt.PyJWKClient:
        if self._jwks_client is None:
            self._jwks_client = jwt.PyJWKClient(self.settings.jwks_url, cache_keys=True, lifespan=600)
        return self._jwks_client

    def verify(self, token: str) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(token)
            algorithm = header.get("alg")
            if algorithm == "HS256":
                if not self.settings.supabase_jwt_secret:
                    raise jwt.InvalidTokenError("HS256 tokens are not accepted by this server")
                key: Any = self.settings.supabase_jwt_secret
            elif algorithm in ASYMMETRIC_ALGORITHMS:
                key = self.jwks_client.get_signing_key_from_jwt(token).key
            else:
                raise jwt.InvalidTokenError("Unsupported token algorithm")
            claims = jwt.decode(
                token,
                key,
                algorithms=[algorithm],
                audience=self.settings.jwt_audience,
                issuer=self.settings.jwt_issuer,
                options={"require": ["exp", "sub", "aud"]},
            )
            UUID(str(claims["sub"]))
            return claims
        except (jwt.PyJWTError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired session",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc


@dataclass(frozen=True)
class CurrentUser:
    id: UUID
    email: str
    role: Role
    claims: dict[str, Any]


def get_db(request: Request) -> Database:
    return request.app.state.db


def get_verifier(request: Request) -> TokenVerifier:
    return request.app.state.verifier


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    verifier: TokenVerifier = Depends(get_verifier),
    db: Database = Depends(get_db),
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    claims = verifier.verify(credentials.credentials)
    # The role always comes from the database, never from client-editable token metadata.
    with db.as_user(claims) as conn:
        profile = conn.execute(
            "select p.id, p.email, p.role, public.current_session_active() as session_active"
            " from public.profiles p where p.id = %s",
            (claims["sub"],),
        ).fetchone()
    if profile is not None and not profile["session_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has ended. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if profile is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No profile for this account")
    return CurrentUser(id=profile["id"], email=profile["email"], role=Role(profile["role"]), claims=claims)


def require_roles(*roles: Role) -> Callable[[CurrentUser], CurrentUser]:
    allowed = set(roles)

    def dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this resource")
        return user

    return dependency
