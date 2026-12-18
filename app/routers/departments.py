"""Department CRUD endpoints (company scoped, ADMIN)."""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.dependencies.auth import require_role
from app.models.company import (
    DepartmentCreate,
    DepartmentRead,
    DepartmentUpdate,
)
from app.models.pagination import Page
from app.services import department_service
from app.utils.pagination import paginate
from app.utils.read import to_read

router = APIRouter(prefix="/api", tags=["Departments"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/departments", response_model=Page[DepartmentRead])
def list_departments(
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """List departments of the caller's company."""
    departments = department_service.list_departments(db, company_id=user.company_id)
    return paginate(
        [to_read(department, DepartmentRead) for department in departments],
        limit=limit,
        offset=offset,
    )


@router.post("/departments", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
def create_department(
    data: Annotated[
        DepartmentCreate,
        Body(
            openapi_examples={
                "HR": {
                    "summary": "Human Resources department",
                    "value": {
                        "company_id": 1,
                        "department_name": "HR",
                        "description": "Human Resources department",
                    },
                },
                "ICT": {
                    "summary": "Information and Communication Technology department",
                    "value": {
                        "company_id": 1,
                        "department_name": "ICT",
                        "description": "Information and Communication Technology department",
                    },
                },
            }
        ),
    ],
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """Create a department."""
    department = department_service.create_department(
        db,
        company_id=user.company_id,
        department_name=data.department_name,
        description=data.description,
    )
    return to_read(department, DepartmentRead)


@router.patch("/departments/{department_id}", response_model=DepartmentRead)
def update_department(
    department_id: int,
    data: Annotated[
        DepartmentUpdate,
        Body(
            openapi_examples={
                "HR": {
                    "summary": "Rename to Human Resources",
                    "value": {
                        "department_name": "HR",
                        "description": "Human Resources department",
                    },
                },
                "ICT": {
                    "summary": "Rename to Information and Communication Technology",
                    "value": {
                        "department_name": "ICT",
                        "description": "Information and Communication Technology department",
                    },
                },
            }
        ),
    ],
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """Update a department."""
    department = department_service.update_department(
        db,
        department_id,
        company_id=user.company_id,
        department_name=data.department_name,
        description=data.description,
    )
    return to_read(department, DepartmentRead)


@router.delete("/departments/{department_id}")
def delete_department(
    department_id: int,
    db: Session = Depends(get_db),
    user=Depends(require_role("ADMIN")),
):
    """Delete a department."""
    department_service.delete_department(db, department_id, company_id=user.company_id)
    return {"message": "Department deleted"}
