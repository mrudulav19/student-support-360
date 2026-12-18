import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


class Database:
    """Connection pool whose queries run under the caller's Supabase identity.

    `as_user` switches each transaction to the `authenticated` role and sets the
    JWT claims, so Row Level Security applies to the API exactly as it does to
    the Supabase client. The API never bypasses RLS for user requests.
    """

    def __init__(self, url: str, min_size: int = 1, max_size: int = 10) -> None:
        self.pool = ConnectionPool(
            url,
            min_size=min_size,
            max_size=max_size,
            open=False,
            # prepare_threshold=None keeps it compatible with Supabase's transaction pooler.
            kwargs={"prepare_threshold": None, "row_factory": dict_row},
        )

    def open(self) -> None:
        self.pool.open(wait=True, timeout=15)

    def close(self) -> None:
        self.pool.close()

    @contextmanager
    def as_user(self, claims: dict[str, Any]) -> Iterator[Connection]:
        with self.pool.connection() as conn:
            with conn.transaction():
                conn.execute(
                    "select set_config('request.jwt.claims', %s, true),"
                    " set_config('request.jwt.claim.sub', %s, true),"
                    " set_config('request.jwt.claim.role', 'authenticated', true)",
                    (json.dumps(claims), str(claims["sub"])),
                )
                conn.execute("set local role authenticated")
                yield conn

    def ping(self) -> bool:
        try:
            with self.pool.connection(timeout=5) as conn:
                conn.execute("select 1")
            return True
        except Exception:
            return False
