"""Member endpoints (member self service + company scoped admin/finance views)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import get_current_member, require_role
from app.models.auth import UserAccount
from app.models.company import Member, MemberCreate, MemberRead, MemberUpdate
from app.models.pagination import Page
from app.services import member_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Members"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentMember = Annotated[Member, Depends(get_current_member)]


@router.get("/members/me", response_model=MemberRead)
def read_current_member(member: CurrentMember):
    """Return the member profile of the current user."""
    return to_read(member, MemberRead)


@router.patch("/members/me", response_model=MemberRead)
def update_current_member(data: MemberUpdate, db: DbSession, member: CurrentMember):
    """Update the member profile of the current user."""
    updated = member_service.update_member(
        db,
        member.member_id,
        company_id=member.company_id,
        full_name=data.full_name,
        phone=data.phone,
        address=data.address,
        status=data.status,
    )
    return to_read(updated, MemberRead)


@router.get("/members", response_model=Page[MemberRead])
def list_members(
    db: DbSession,
    user: Annotated[UserAccount, Depends(require_role("ADMIN", "FINANCE"))],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List members of the caller's company."""
    members = member_service.list_members(db, company_id=user.company_id)
    return paginate(
        [to_read(member, MemberRead) for member in members],
        limit=limit,
        offset=offset,
    )


@router.post("/members", response_model=MemberRead, status_code=status.HTTP_201_CREATED)
def create_member(
    data: MemberCreate,
    db: DbSession,
    user: Annotated[UserAccount, Depends(require_role("ADMIN"))],
):
    """Create a member profile for a user of the caller's company."""
    member = member_service.create_member(
        db,
        user_id=data.user_id,
        company_id=user.company_id,
        national_id=data.national_id,
        full_name=data.full_name,
        phone=data.phone,
        address=data.address,
    )
    return to_read(member, MemberRead)


@router.get("/members/{member_id}", response_model=MemberRead)
def get_member(
    member_id: int,
    db: DbSession,
    user: Annotated[UserAccount, Depends(require_role("ADMIN", "FINANCE"))],
):
    """Fetch a member of the caller's company."""
    member = member_service.get_member(db, member_id, company_id=user.company_id)
    return to_read(member, MemberRead)


@router.patch("/members/{member_id}", response_model=MemberRead)
def update_member(
    member_id: int,
    data: MemberUpdate,
    db: DbSession,
    user: Annotated[UserAccount, Depends(require_role("ADMIN", "FINANCE"))],
):
    """Update a member profile."""
    member = member_service.update_member(
        db,
        member_id,
        company_id=user.company_id,
        full_name=data.full_name,
        phone=data.phone,
        address=data.address,
        status=data.status,
    )
    return to_read(member, MemberRead)
