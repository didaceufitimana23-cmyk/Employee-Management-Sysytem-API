"""Company onboarding, review and management endpoints."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.company import (
    CompanyCreate,
    CompanyRead,
    CompanyStatus,
    CompanyUpdate,
)
from app.models.pagination import Page
from app.services import company_service, email_service as email_svc
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Companies"])

DbSession = Annotated[Session, Depends(get_db)]


class CompanyReviewPayload(BaseModel):
    status: CompanyStatus
    rejection_reason: str | None = None


class CompanyStatusPayload(BaseModel):
    status: CompanyStatus


@router.post("/companies", response_model=CompanyRead, status_code=status.HTTP_201_CREATED)
def register_company(
    data: Annotated[
        CompanyCreate,
        Body(
            openapi_examples={
                "RP KIGALI COLLEGE": {
                    "summary": "RP KIGALI COLLEGE registration",
                    "value": {
                        "company_name": "RP KIGALI COLLEGE",
                        "registration_number": "RP-KIGALI-COLLEGE-001",
                        "registration_certificate": "companies/rp-kigali-college-certificate.pdf",
                        "phone": "+250788000200",
                        "email": "info@rpkigalicollege.example.com",
                        "address": "Kigali, Rwanda",
                        "admin_username": "rp_kigali_admin",
                        "admin_email": "rp.kigali.admin@example.com",
                        "admin_national_id": "RP-KIGALI-ADMIN-NID-001",
                        "admin_password": "ChangeMe123!",
                    },
                }
            },
        ),
    ],
    db: DbSession,
):
    """Public company registration: creates a PENDING company with its first INACTIVE ADMIN."""
    company = company_service.create_company(
        db,
        company_name=data.company_name,
        registration_number=data.registration_number,
        registration_certificate=data.registration_certificate,
        phone=data.phone,
        email=data.email,
        address=data.address,
        admin_username=data.admin_username,
        admin_email=data.admin_email,
        admin_national_id=data.admin_national_id,
        admin_password=data.admin_password,
    )
    return to_read(company, CompanyRead)


@router.get("/companies", response_model=Page[CompanyRead])
def list_companies(
    db: Session = Depends(get_db),
    user=Depends(require_role("SUPER_ADMIN")),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List all companies (SUPER_ADMIN only)."""
    companies = company_service.list_companies(db)
    return paginate(
        [to_read(company, CompanyRead) for company in companies],
        limit=limit,
        offset=offset,
    )


@router.get("/companies/{company_id}", response_model=CompanyRead)
def get_company(company_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Fetch a company: SUPER_ADMIN may view any, ADMIN only their own."""
    if user.company_id != company_id and (
        user.role is None or user.role.role_name != "SUPER_ADMIN"
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found")
    company = company_service.get_company(db, company_id)
    return to_read(company, CompanyRead)


@router.patch("/companies/{company_id}", response_model=CompanyRead)
def update_company(
    company_id: int,
    data: CompanyUpdate,
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """Update a company (ADMIN of the same company)."""
    if user.company_id != company_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found")
    company = company_service.update_company(
        db,
        company_id,
        company_name=data.company_name,
        phone=data.phone,
        email=data.email,
        address=data.address,
        registration_certificate=data.registration_certificate,
    )
    return to_read(company, CompanyRead)


@router.patch("/companies/{company_id}/review", response_model=CompanyRead)
def review_company(
    company_id: int,
    data: CompanyReviewPayload,
    db: Session = Depends(get_db),
    user=Depends(require_role("SUPER_ADMIN")),
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    """Approve or reject a pending company (SUPER_ADMIN)."""
    company = company_service.review_company(
        db,
        company_id=company_id,
        status=data.status,
        rejection_reason=data.rejection_reason,
        reviewer_user_id=user.user_id,
    )
    # ------------------------------------------------------------------
    # Send a simple approval e‑mail to the admin address that was used when
    # the company was created (stored in the seed data as
    # ``admin1@seed.example.com`` etc.).  In a production deployment you would
    # fetch the real admin e‑mail from the database.
    # ------------------------------------------------------------------
    dummy_admin_email = "admin1@seed.example.com"  # noqa: S105 – dummy for demo
    background_tasks.add_task(
        email_svc.send_company_approved_email,
        email=dummy_admin_email,
        admin_name="Admin",
        company_name=company.company_name,
        login_url="http://127.0.0.1:8000/api/auth/login",
    )
    return to_read(company, CompanyRead)


@router.patch("/companies/{company_id}/status", response_model=CompanyRead)
def set_company_status(
    company_id: int,
    data: CompanyStatusPayload,
    db: Session = Depends(get_db),
    user=Depends(require_role("SUPER_ADMIN")),
):
    """Suspend or reactivate a company (SUPER_ADMIN)."""
    company = company_service.set_company_status(
        db,
        company_id=company_id,
        status=data.status,
        changed_by=user.user_id,
    )
    return to_read(company, CompanyRead)
