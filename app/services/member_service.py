"""Member (borrower) profile management scoped to a company."""

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.auth import UserAccount
from app.models.company import Member


def list_members(
    db: Session,
    *,
    company_id: int,
    status: str | None = None,
) -> list[Member]:
    """List members of a company, optionally filtered by status."""
    query = db.query(Member).filter(Member.company_id == company_id)
    if status is not None:
        query = query.filter(Member.status == status)
    return query.order_by(Member.member_id).all()


def get_member(db: Session, member_id: int, *, company_id: int) -> Member:
    """Fetch a member of a company or raise a 404."""
    member = db.get(Member, member_id)
    if member is None or member.company_id != company_id:
        raise exceptions.NotFound(detail="Member not found")
    return member


def create_member(
    db: Session,
    *,
    user_id: int,
    company_id: int,
    national_id: str,
    full_name: str,
    phone: str | None,
    address: str | None,
) -> Member:
    """Create a member profile for a user of the company."""
    user = db.get(UserAccount, user_id)
    if user is None or user.company_id != company_id:
        raise exceptions.NotFound(detail="User not found")
    if user.role is None or user.role.role_name != "MEMBER":
        raise exceptions.BusinessRuleError(
            detail="Only users with the MEMBER role can have a member profile"
        )
    member = Member(
        user_id=user_id,
        company_id=company_id,
        national_id=national_id,
        full_name=full_name,
        phone=phone,
        address=address,
        status="ACTIVE",
    )
    db.add(member)
    db.flush()
    return member


def update_member(
    db: Session,
    member_id: int,
    *,
    company_id: int,
    full_name: str | None = None,
    phone: str | None = None,
    address: str | None = None,
    status: str | None = None,
) -> Member:
    """Update a member profile."""
    member = get_member(db, member_id, company_id=company_id)
    if full_name is not None:
        member.full_name = full_name
    if phone is not None:
        member.phone = phone
    if address is not None:
        member.address = address
    if status is not None:
        member.status = status
    return member


def get_member_for_user(db: Session, user_id: int, *, company_id: int) -> Member:
    """Return the member profile of a user inside a company."""
    member = (
        db.query(Member)
        .filter(Member.user_id == user_id, Member.company_id == company_id)
        .first()
    )
    if member is None:
        raise exceptions.NotFound(detail="Member profile not found")
    return member
