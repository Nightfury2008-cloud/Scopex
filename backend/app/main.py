from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api import (
    assessments,
    audit,
    demo,
    evidence,
    findings,
    imports,
    reports,
    runs,
    scope,
    system,
)
from app.config import APP_NAME, TAGLINE, settings
from app.core.security import LocalSecurityMiddleware
from app.db.maintenance import recover_stale_runs
from app.db.migrate import run_migrations

FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    run_migrations()
    recover_stale_runs()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=f"{APP_NAME} API",
        version=__version__,
        description=f"{APP_NAME} — {TAGLINE}. Local-first authorized security assessment.",
        lifespan=lifespan,
    )
    app.add_middleware(LocalSecurityMiddleware)

    for module in (
        assessments,
        scope,
        runs,
        evidence,
        findings,
        imports,
        reports,
        audit,
        system,
        demo,
    ):
        app.include_router(module.router)

    if FRONTEND_DIST.is_dir():
        assets = FRONTEND_DIST / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa_fallback(full_path: str):
            if full_path == "api" or full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API endpoint not found")
            candidate = (FRONTEND_DIST / full_path).resolve()
            try:
                candidate.relative_to(FRONTEND_DIST.resolve())
            except ValueError:
                return FileResponse(FRONTEND_DIST / "index.html")
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(FRONTEND_DIST / "index.html")

    return app


app = create_app()
