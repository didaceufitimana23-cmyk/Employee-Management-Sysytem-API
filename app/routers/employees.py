"""Employee (payroll) CRUD endpoints (company scoped, ADMIN)."""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import require_role
from app.models.company import (
    EmployeeCreate,
    EmployeeRead,
    EmployeeUpdate,
)
from app.models.pagination import Page
from app.services import employee_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Employees"])

DbSession = Annotated[Session, Depends(get_db)]


class EmployeeCreateData(EmployeeCreate):
    """Create payload (company fields resolved from the caller)."""


@router.get("/employees", response_model=Page[EmployeeRead])
def list_employees(
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
    department_id: int | None = None,
    status: str | None = None,
    search: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List employees of the company with filters."""
    employees = employee_service.list_employees(
        db,
        company_id=user.company_id,
        department_id=department_id,
        status=status,
        search=search,
    )
    return paginate(
        [to_read(employee, EmployeeRead) for employee in employees],
        limit=limit,
        offset=offset,
    )


@router.post("/employees", response_model=EmployeeRead, status_code=status.HTTP_201_CREATED)
def create_employee(
    data: Annotated[
        EmployeeCreateData,
        Body(
            openapi_examples={
                "Gashema": {
                    "summary": "Gashema ICT employee",
                    "value": {
                        "company_id": 1,
                        "department_id": 7,
                        "employee_number": "EMP-GASHEMA-ICT-001",
                        "national_id": "GASHEMA-NID-001",
                        "first_name": "Gashema",
                        "last_name": "",
                        "email": "gashema@example.com",
                        "phone": "+250788000124",
                        "position": "ICT Employee",
                        "salary": 850000,
                        "employment_date": "2026-01-01",
                    },
                }
            },
        ),
    ],
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """Create an employee record."""
    employee = employee_service.create_employee(
        db,
        company_id=user.company_id,
        department_id=data.department_id,
        employee_number=data.employee_number,
        national_id=data.national_id,
        first_name=data.first_name,
        last_name=data.last_name,
        email=data.email,
        phone=data.phone,
        position=data.position,
        salary=data.salary,
        employment_date=data.employment_date,
    )
    return to_read(employee, EmployeeRead)


@router.get("/employees/{employee_id}", response_model=EmployeeRead)
def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """Fetch an employee of the caller's company."""
    employee = employee_service.get_employee(db, employee_id, company_id=user.company_id)
    return to_read(employee, EmployeeRead)


@router.patch("/employees/{employee_id}", response_model=EmployeeRead)
def update_employee(
    employee_id: int,
    data: EmployeeUpdate,
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """Update an employee."""
    employee = employee_service.update_employee(
        db,
        employee_id,
        company_id=user.company_id,
        department_id=data.department_id,
        first_name=data.first_name,
        last_name=data.last_name,
        email=data.email,
        phone=data.phone,
        position=data.position,
        salary=data.salary,
        employment_date=data.employment_date,
        status=data.status,
    )
    return to_read(employee, EmployeeRead)


@router.delete("/employees/{employee_id}")
def delete_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """Delete an employee record."""
    employee_service.delete_employee(db, employee_id, company_id=user.company_id)
    return {"message": "Employee deleted"}
