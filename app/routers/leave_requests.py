from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.auth import UserAccount
from app.models.base import LeaveStatus
from app.models.hr import LeaveCreate, LeaveRead, LeaveReview
from app.models.pagination import Page
from app.services import hr_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["LeaveRequests"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[UserAccount, Depends(get_current_user)]
HrAdmin = Annotated[UserAccount, Depends(require_role("ADMIN", "HR"))]


@router.get("/leave-requests", response_model=Page[LeaveRead])
def list_leave(
    db: DbSession,
    user: HrAdmin,
    employee_id: int | None = None,
    leave_status: LeaveStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    rows = hr_service.list_leave(
        db,
        company_id=user.company_id,
        employee_id=employee_id,
        status=leave_status,
    )
    return paginate([to_read(row, LeaveRead) for row in rows], limit, offset)


@router.post("/leave-requests", response_model=LeaveRead, status_code=status.HTTP_201_CREATED)
def create_leave(data: LeaveCreate, db: DbSession, user: CurrentUser):
    row = hr_service.create_leave(
        db,
        user=user,
        leave_type=data.leave_type,
        start_date=data.start_date,
        end_date=data.end_date,
        reason=data.reason,
    )
    return to_read(row, LeaveRead)


@router.get("/leave-requests/{leave_id}", response_model=LeaveRead)
def get_leave(leave_id: int, db: DbSession, user: CurrentUser):
    row = hr_service.get_leave(db, leave_id, company_id=user.company_id)
    if user.role.role_name == "EMPLOYEE" and row.employee_id != user.employee_id:
        from app.core import exceptions

        raise exceptions.NotFound(detail="Leave request not found")
    return to_read(row, LeaveRead)


@router.patch("/leave-requests/{leave_id}/review", response_model=LeaveRead)
def review_leave(
    leave_id: int,
    data: LeaveReview,
    db: DbSession,
    user: HrAdmin,
):
    row = hr_service.review_leave(
        db,
        leave_id,
        company_id=user.company_id,
        reviewer_id=user.user_id,
        status=data.status,
    )
    return to_read(row, LeaveRead)


@router.patch("/leave-requests/{leave_id}/cancel", response_model=LeaveRead)
def cancel_leave(leave_id: int, db: DbSession, user: CurrentUser):
    return to_read(hr_service.cancel_leave(db, leave_id, user=user), LeaveRead)


@router.delete("/leave-requests/{leave_id}")
def delete_leave(leave_id: int, db: DbSession, user: HrAdmin):
    hr_service.delete_leave(db, leave_id, company_id=user.company_id)
    return {"message": "Leave request deleted"}
