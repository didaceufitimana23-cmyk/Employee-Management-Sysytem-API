from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.auth import UserAccount
from app.models.base import PayrollStatus
from app.models.hr import PayrollCreate, PayrollRead, PayrollUpdate
from app.models.pagination import Page
from app.services import hr_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Payroll"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[UserAccount, Depends(get_current_user)]
HrAdmin = Annotated[UserAccount, Depends(require_role("ADMIN", "HR"))]


@router.get("/payroll", response_model=Page[PayrollRead])
def list_payroll(
    db: DbSession,
    user: HrAdmin,
    employee_id: int | None = None,
    payroll_status: PayrollStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    rows = hr_service.list_payroll(
        db,
        company_id=user.company_id,
        employee_id=employee_id,
        status=payroll_status,
    )
    return paginate([to_read(row, PayrollRead) for row in rows], limit, offset)


@router.post("/payroll", response_model=PayrollRead, status_code=status.HTTP_201_CREATED)
def create_payroll(data: PayrollCreate, db: DbSession, user: HrAdmin):
    row = hr_service.create_payroll(
        db,
        company_id=user.company_id,
        employee_id=data.employee_id,
        period_start=data.period_start,
        period_end=data.period_end,
        basic_salary=data.basic_salary,
        allowances=data.allowances,
        deductions=data.deductions,
    )
    return to_read(row, PayrollRead)


@router.get("/payroll/{payroll_id}", response_model=PayrollRead)
def get_payroll(payroll_id: int, db: DbSession, user: CurrentUser):
    row = hr_service.get_payroll(db, payroll_id, company_id=user.company_id)
    if user.role.role_name == "EMPLOYEE" and row.employee_id != user.employee_id:
        from app.core import exceptions

        raise exceptions.NotFound(detail="Payroll record not found")
    return to_read(row, PayrollRead)


@router.patch("/payroll/{payroll_id}", response_model=PayrollRead)
def update_payroll(
    payroll_id: int,
    data: PayrollUpdate,
    db: DbSession,
    user: HrAdmin,
):
    row = hr_service.update_payroll(
        db,
        payroll_id,
        company_id=user.company_id,
        basic_salary=data.basic_salary,
        allowances=data.allowances,
        deductions=data.deductions,
        status=data.status,
    )
    return to_read(row, PayrollRead)


@router.delete("/payroll/{payroll_id}")
def delete_payroll(payroll_id: int, db: DbSession, user: HrAdmin):
    hr_service.delete_payroll(db, payroll_id, company_id=user.company_id)
    return {"message": "Payroll record deleted"}
