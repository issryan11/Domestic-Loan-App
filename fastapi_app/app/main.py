from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routers import (
    accounting_web,
    admin_reports_web,
    api_v1,
    auth_web,
    dashboard_web,
    facilities_web,
    profiles_web,
)
from app.security import WebAuthRedirect
from app.seed import initialize_database

APP_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        initialize_database(db)
    yield


app = FastAPI(
    title="TCS Sovereign Microfinance & Treasury Core",
    description=(
        "Institutional credit origination, double-entry general ledger, maker-checker-approver "
        "governance, dynamic KYC parameterization, and regulatory reporting (FastAPI + PostgreSQL)."
    ),
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="tcs_flash_session",
    same_site="lax",
)

app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
app.mount("/uploads", StaticFiles(directory=str(settings.upload_dir.parent)), name="uploads")


@app.exception_handler(WebAuthRedirect)
async def handle_web_auth_redirect(request: Request, exc: WebAuthRedirect):
    return RedirectResponse(url=exc.location, status_code=303)


@app.get("/health", tags=["System Health"])
def healthcheck():
    return {
        "status": "online",
        "service": settings.app_name,
        "version": settings.app_version,
        "currency": settings.currency_code,
        "engine": "postgresql+sqlalchemy2",
    }


# Mount REST API v1 and Luxury Server-Rendered Web Routers
app.include_router(api_v1.router)
app.include_router(auth_web.router)
app.include_router(dashboard_web.router)
app.include_router(accounting_web.router)
app.include_router(facilities_web.router)
app.include_router(profiles_web.router)
app.include_router(admin_reports_web.router)
