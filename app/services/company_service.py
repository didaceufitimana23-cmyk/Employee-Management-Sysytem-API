"""Company onboarding, review, suspension and updates."""

import re

from sqlalchemy.orm import Session

from app.core import exceptions
from app.core.security import hash_password
from app.models.auth import Role, UserAccount
from app.models.base import CompanyStatus, RoleName, UserStatus
from app.models.company import Company
from app.services import audit_service


def _generate_registration_number(db: Session) -> str:
    """Generate the next registration number based on existing ones (pattern SEED-CO-###)."""
    max_num = 0
    for (reg,) in db.query(Company.registration_number).all():
        m = re.search(r"(\d+)$", reg)
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"SEED-CO-{max_num + 1:03d}"


def get_company(db: Session, company_id: int) -> Company:
    """Fetch a company by id or raise a 404."""
    company = db.get(Company, company_id)
    if company is None:
        raise exceptions.NotFound(detail="Company not found")
    return company


def create_company(
    db: Session,
    *,
    company_name: str,
    registration_number: str | None,
    registration_certificate: str,
    phone: str | None,
    email: str | None,
    address: str | None,
    admin_username: str,
    admin_email: str,
    admin_national_id: str,
    admin_password: str,
) -> Company:
    """Public registration: create a PENDING company with its first (INACTIVE) ADMIN."""
    # Auto‑generate registration number if not provided
    if registration_number is None:
        registration_number = _generate_registration_number(db)

    # Check that the registration number is still unique
    if (
        db.query(Company)
        .filter(Company.registration_number == registration_number)
        .first()
        is not None
    ):
        raise exceptions.Conflict(detail="Registration number already exists")

    # Verify that the admin’s unique fields are not already taken
    existing_email = (
        db.query(UserAccount)
        .filter(UserAccount.email == admin_email)
        .first()
    )
    existing_username = (
        db.query(UserAccount)
        .filter(UserAccount.username == admin_username)
        .first()
    )
    existing_national = (
        db.query(UserAccount)
        .filter(UserAccount.national_id == admin_national_id)
        .first()
    )

    if existing_email:
        raise exceptions.BusinessRuleError(detail="Email already exists")
    if existing_username:
        raise exceptions.BusinessRuleError(detail="Username already exists")
    if existing_national:
        raise exceptions.BusinessRuleError(detail="National ID already exists")

    company = Company(
        company_name=company_name,
        registration_number=registration_number,
        registration_certificate=registration_certificate,
        phone=phone,
        email=email,
        address=address,
        status=CompanyStatus.PENDING,
    )
    db.add(company)
    db.flush()

    admin_role = db.query(Role).filter(Role.role_name == RoleName.ADMIN.value).first()
    if admin_role is None:
        raise exceptions.BusinessRuleError(detail="ADMIN role is not seeded")

    admin = UserAccount(
        company_id=company.company_id,
        role_id=admin_role.role_id,
        national_id=admin_national_id,
        username=admin_username,
        email=admin_email,
        password_hash=hash_password(admin_password),
        status=UserStatus.INACTIVE,
    )
    db.add(admin)
    db.flush()
    return company


def list_companies(db: Session) -> list[Company]:
    """List all companies (SUPER_ADMIN only)."""
    return db.query(Company).order_by(Company.created_at.desc()).all()


def update_company(
    db: Session,
    company_id: int,
    *,
    company_name: str | None = None,
    phone: str | None = None,
    email: str | None = None,
    address: str | None = None,
    registration_certificate: str | None = None,
) -> Company:
    """Update a company (ADMIN of the same company)."""
    company = get_company(db, company_id)
    if company_name is not None:
        company.company_name = company_name
    if phone is not None:
        company.phone = phone
    if email is not None:
        company.email = email
    if address is not None:
        company.address = address
    if registration_certificate is not None:
        company.registration_certificate = registration_certificate
    return company


def review_company(
    db: Session,
    *,
    company_id: int,
    status: CompanyStatus,
    rejection_reason: str | None,
    reviewer_user_id: int,
) -> Company:
    """Approve (ACTIVE + admin activated) or reject (REJECTED) a company."""
    company = get_company(db, company_id)

    if status == CompanyStatus.APPROVED:
        company.status = CompanyStatus.ACTIVE
        company.approved_by = reviewer_user_id
        company.rejection_reason = None
    elif status == CompanyStatus.REJECTED:
        if not rejection_reason:
            raise exceptions.BusinessRuleError(detail="Rejection reason is required")
        company.status = CompanyStatus.REJECTED
        company.rejection_reason = rejection_reason
    else:
        raise exceptions.BusinessRuleError(detail="Unsupported company review status")

    if status == CompanyStatus.APPROVED or status == CompanyStatus.REJECTED:
        _set_company_admin_status(db, company_id=company_id, active=(status == CompanyStatus.APPROVED))

    audit_service.log_action(
        db,
        user_id=reviewer_user_id,
        action=f"company_{status.value.lower()}",
        table_name="company",
        record_id=company_id,
        description=f"Company {company.company_name} {status.value}",
    )
    return company


def set_company_status(
    db: Session,
    *,
    company_id: int,
    status: CompanyStatus,
    changed_by: int,
) -> Company:
    """Suspend / reactivate a company (SUPER_ADMIN)."""
    company = get_company(db, company_id)
    company.status = status
    if status == CompanyStatus.ACTIVE:
        company.approved_by = changed_by
        company.rejection_reason = None
    audit_service.log_action(
        db,
        user_id=changed_by,
        action=f"company_{status.value.lower()}",
        table_name="company",
        record_id=company_id,
        description=f"Company {company.company_name} status -> {status.value}",
    )
    return company


def _set_company_admin_status(db: Session, *, company_id: int, active: bool) -> None:
    """Activate (approve) or keep inactive (reject) the first ADMIN user of a company."""
    admin_role = db.query(Role).filter(Role.role_name == RoleName.ADMIN.value).first()
    if admin_role is None:
        return
    admin_user = (
        db.query(UserAccount)
        .join(Role, Role.role_id == UserAccount.role_id)
        .filter(
            UserAccount.company_id == company_id,
            Role.role_name == RoleName.ADMIN.value,
        )
        .first()
    )
    if admin_user is not None and active:
        admin_user.status = UserStatus.ACTIVE
        admin_user.status_managed_by = None
