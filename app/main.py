"""Employee Management System API - FastAPI application."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core import exceptions
from app.core.config import settings
from app.routers import all_routers
from app.services import auth as auth_service

logger = logging.getLogger(__name__)

OPENAPI_TAGS = [
    {"name": "Auth", "description": "Login, logout, profile, password and transaction PIN."},
    {"name": "Users", "description": "Company users and employee account access."},
    {"name": "Roles", "description": "Platform role catalogue."},
    {"name": "Companies", "description": "Organization onboarding, review and status changes."},
    {"name": "Departments", "description": "Company departments."},
    {"name": "Employees", "description": "Employee directory and profile management."},
    {"name": "Attendance", "description": "Daily attendance, check-in and check-out."},
    {"name": "LeaveRequests", "description": "Employee leave requests and approvals."},
    {"name": "Payroll", "description": "Payroll periods, net salary and payment status."},
    {"name": "Dashboard", "description": "Platform, company admin and employee dashboards."},
    {"name": "Health", "description": "Service health."},
]

_scheduler = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: optionally start the APScheduler."""
    global _scheduler
    if settings.SCHEDULER_ENABLED:
        try:
            from apscheduler.schedulers.background import BackgroundScheduler

            from app.db.database import SessionLocal
            from app.services.job_service import run_daily_overdue_job

            def _run_job() -> None:
                db = SessionLocal()
                try:
                    run_daily_overdue_job(db)
                finally:
                    db.close()

            _scheduler = BackgroundScheduler()
            _scheduler.add_job(
                _run_job,
                "cron",
                hour=settings.SCHEDULER_HOUR,
                id="daily_overdue_job",
                replace_existing=True,
            )
            _scheduler.start()
            logger.info("APScheduler started (daily overdue job)")
        except ImportError:  # pragma: no cover - optional dependency
            logger.warning("APScheduler is not installed; scheduler disabled")
            _scheduler = None
    yield
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


app = FastAPI(
    title="Employee Management System API",
    description="Complete REST API for employee, department, attendance, leave and payroll management.",
    lifespan=lifespan,
    openapi_tags=OPENAPI_TAGS,
)

for router in all_routers:
    app.include_router(router)


@app.get("/", include_in_schema=False)
async def index():
    return RedirectResponse(url="/login")


@app.get("/login", include_in_schema=False)
async def login_page():
    return FileResponse(Path(__file__).parent / "static" / "login.html")


@app.get("/documentation", include_in_schema=False)
async def documentation_page():
    return FileResponse(Path(__file__).parent / "static" / "documentation.html")


@app.get("/health", tags=["Health"])
async def root():
    return {"message": "Api is up and running!"}


# --------------------------------------------------------------- exception handlers
@app.exception_handler(exceptions.AppException)
async def app_exception_handler(request, exc: exceptions.AppException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(auth_service.UserAlreadyExists)
async def user_already_exists_handler(request, exc: auth_service.UserAlreadyExists):
    return JSONResponse(status_code=400, content={"detail": "User Already Exist"})


@app.exception_handler(auth_service.InvalidCredentials)
async def invalid_credentials_handler(request, exc: auth_service.InvalidCredentials):
    return JSONResponse(status_code=401, content={"detail": "Invalid Credential"})


@app.exception_handler(auth_service.InactiveUser)
async def inactive_user_handler(request, exc: auth_service.InactiveUser):
    return JSONResponse(status_code=403, content={"detail": "Account is not active"})


@app.exception_handler(auth_service.UserNotFound)
async def user_not_found_handler(request, exc: auth_service.UserNotFound):
    return JSONResponse(status_code=404, content={"detail": "User not found"})


@app.exception_handler(auth_service.CompanyNotFound)
async def company_not_found_handler(request, exc: auth_service.CompanyNotFound):
    return JSONResponse(status_code=404, content={"detail": "Company not found"})


@app.exception_handler(auth_service.RoleNotFound)
async def role_not_found_handler(request, exc: auth_service.RoleNotFound):
    return JSONResponse(status_code=500, content={"detail": "Roles are not set up. Run create_tables.py to seed them."})


@app.exception_handler(auth_service.InvalidToken)
async def invalid_token_handler(request, exc: auth_service.InvalidToken):
    return JSONResponse(status_code=401, content={"detail": "Invalid token"})


@app.exception_handler(auth_service.CompanyNotActive)
async def company_not_active_handler(request, exc: auth_service.CompanyNotActive):
    return JSONResponse(status_code=403, content={"detail": "Company is not active"})


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request, exc: SQLAlchemyError):
    """Map database constraint / trigger failures to clean 400/409 responses."""
    detail = "Business rule violated"
    status_code = 400
    orig = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    constraint = getattr(diag, "constraint_name", None) if diag is not None else None
    message = str(orig or exc).lower()

    if "insufficient" in message or (constraint and "current_balance" in constraint):
        status_code = 409
        detail = "Insufficient bank account balance"
    elif "open loan application" in message:
        status_code = 409
        detail = "Member already has an open loan application"
    elif "open loan" in message:
        status_code = 409
        detail = "Member already has an open loan"
    elif "verified collateral" in message:
        detail = "At least one verified collateral is required"
    elif "initiated by a finance" in message:
        detail = "Financial transactions must be initiated by a FINANCE user"
    elif "unique" in message or "duplicate" in message:
        status_code = 409
        detail = "A record with the same unique value already exists"
    return JSONResponse(status_code=status_code, content={"detail": detail})


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(exc.errors())})
