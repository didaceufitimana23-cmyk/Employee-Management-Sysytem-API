"""Department CRUD scoped to a company."""

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.company import Company, Department


def list_departments(db: Session, *, company_id: int) -> list[Department]:
    """List departments of a company."""
    return (
        db.query(Department)
        .filter(Department.company_id == company_id)
        .order_by(Department.department_id)
        .all()
    )


def create_department(
    db: Session, *, company_id: int, department_name: str, description: str | None
) -> Department:
    """Create a department inside a company."""
    company = db.get(Company, company_id)
    if company is None:
        raise exceptions.NotFound(detail="Company not found")
    department = Department(
        company_id=company_id,
        department_name=department_name,
        description=description,
    )
    db.add(department)
    db.flush()
    return department


def update_department(
    db: Session,
    department_id: int,
    *,
    company_id: int,
    department_name: str | None,
    description: str | None,
) -> Department:
    """Update a department (name / description)."""
    department = db.get(Department, department_id)
    if department is None or department.company_id != company_id:
        raise exceptions.NotFound(detail="Department not found")
    if department_name is not None:
        department.department_name = department_name
    if description is not None:
        department.description = description
    return department


def delete_department(db: Session, department_id: int, *, company_id: int) -> None:
    """Delete a department."""
    department = db.get(Department, department_id)
    if department is None or department.company_id != company_id:
        raise exceptions.NotFound(detail="Department not found")
    db.delete(department)
    db.flush()
