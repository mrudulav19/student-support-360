from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import logging

from fastapi import FastAPI, Request
from starlette.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from app.auth import TokenVerifier
from app.config import Settings, get_settings
from app.db import Database
from app.errors import register_error_handlers
from app.routers import (
    admin,
    analytics,
    assignments,
    attendance,
    courses,
    exams,
    health,
    me,
    student,
    students,
    teacher,
    warnings,
)
from app.warnings import refresh_queued

log = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, db: Database | None = None) -> FastAPI:
    settings = settings or get_settings()
    database = db or Database(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database.open()
        yield
        database.close()

    app = FastAPI(
        title="Student Support 360 API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.state.db = database
    app.state.verifier = TokenVerifier(settings)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    register_error_handlers(app)

    @app.middleware("http")
    async def refresh_warnings_after_writes(request: Request, call_next):
        """Academic record changes queue students (database triggers); evaluate them straight away."""
        response = await call_next(request)
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and response.status_code < 400:
            try:
                await run_in_threadpool(_refresh_queue, database)
            except Exception:  # a failed refresh must not turn a saved change into an error
                log.exception("warning refresh failed")
        return response

    for router in (
        health.router,
        me.router,
        admin.router,
        teacher.router,
        student.router,
        students.router,
        courses.router,
        assignments.router,
        attendance.router,
        exams.router,
        analytics.router,
        warnings.router,
    ):
        app.include_router(router, prefix="/api")
    return app


def _refresh_queue(database: Database) -> None:
    with database.system() as conn:
        refresh_queued(conn)


def get_app() -> FastAPI:
    return create_app()
