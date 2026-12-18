from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.auth import UserAccount
from app.models.base import AttendanceStatus
from app.models.hr import AttendanceCreate, AttendanceRead, AttendanceUpdate
from app.models.pagination import Page
from app.services import hr_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Attendance"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[UserAccount, Depends(get_current_user)]
HrAdmin = Annotated[UserAccount, Depends(require_role("ADMIN", "HR"))]


@router.get("/attendance", response_model=Page[AttendanceRead])
def list_attendance(
    db: DbSession,
    user: HrAdmin,
    employee_id: int | None = None,
    attendance_date: date | None = None,
    attendance_status: AttendanceStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    rows = hr_service.list_attendance(
        db,
        company_id=user.company_id,
        employee_id=employee_id,
        attendance_date=attendance_date,
        status=attendance_status,
    )
    return paginate([to_read(row, AttendanceRead) for row in rows], limit, offset)


@router.post("/attendance", response_model=AttendanceRead, status_code=status.HTTP_201_CREATED)
def create_attendance(data: AttendanceCreate, db: DbSession, user: HrAdmin):
    row = hr_service.create_attendance(
        db,
        company_id=user.company_id,
        employee_id=data.employee_id,
        attendance_date=data.attendance_date,
        check_in_time=data.check_in_time,
        check_out_time=data.check_out_time,
        status=data.status,
        notes=data.notes,
    )
    return to_read(row, AttendanceRead)


@router.get("/attendance/{attendance_id}", response_model=AttendanceRead)
def get_attendance(attendance_id: int, db: DbSession, user: HrAdmin):
    return to_read(
        hr_service.get_attendance(db, attendance_id, company_id=user.company_id),
        AttendanceRead,
    )


@router.patch("/attendance/{attendance_id}", response_model=AttendanceRead)
def update_attendance(
    attendance_id: int,
    data: AttendanceUpdate,
    db: DbSession,
    user: HrAdmin,
):
    row = hr_service.update_attendance(
        db,
        attendance_id,
        company_id=user.company_id,
        check_in_time=data.check_in_time,
        check_out_time=data.check_out_time,
        status=data.status,
        notes=data.notes,
    )
    return to_read(row, AttendanceRead)


@router.delete("/attendance/{attendance_id}")
def delete_attendance(attendance_id: int, db: DbSession, user: HrAdmin):
    hr_service.delete_attendance(db, attendance_id, company_id=user.company_id)
    return {"message": "Attendance record deleted"}


@router.post("/attendance/check-in", response_model=AttendanceRead)
def check_in(db: DbSession, user: CurrentUser):
    return to_read(hr_service.check_in(db, user=user), AttendanceRead)


@router.post("/attendance/check-out", response_model=AttendanceRead)
def check_out(db: DbSession, user: CurrentUser):
    return to_read(hr_service.check_out(db, user=user), AttendanceRead)
