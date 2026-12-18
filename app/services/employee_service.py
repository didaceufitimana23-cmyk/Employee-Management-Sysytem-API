"""Employee (payroll) CRUD scoped to a company with filters."""

from datetime import date
from decimal import Decimal

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.company import Company, Department, Employee


def list_employees(
    db: Session,
    *,
    company_id: int,
    department_id: int | None = None,
    status: str | None = None,
    search: str | None = None,
) -> list[Employee]:
    """List employees of a company with optional filters."""
    query = db.query(Employee).filter(Employee.company_id == company_id)
    if department_id is not None:
        query = query.filter(Employee.department_id == department_id)
    if status is not None:
        query = query.filter(Employee.status == status)
    if search is not None:
        like = f"%{search}%"
        query = query.filter(
            or_(
                Employee.first_name.ilike(like),
                Employee.last_name.ilike(like),
                Employee.email.ilike(like),
                Employee.employee_number.ilike(like),
            )
        )
    return query.order_by(Employee.employee_id).all()


def get_employee(db: Session, employee_id: int, *, company_id: int) -> Employee:
    """Fetch an employee of a company or raise a 404."""
    employee = db.get(Employee, employee_id)
    if employee is None or employee.company_id != company_id:
        raise exceptions.NotFound(detail="Employee not found")
    return employee


def create_employee(
    db: Session,
    *,
    company_id: int,
    department_id: int | None,
    employee_number: str,
    national_id: str,
    first_name: str,
    last_name: str,
    email: str | None,
    phone: str | None,
    position: str | None,
    salary: Decimal | None,
    employment_date: date | None,
) -> Employee:
    """Create an employee record (company payroll list)."""
    company = db.get(Company, company_id)
    if company is None:
        raise exceptions.NotFound(detail="Company not found")
    if department_id is not None:
        department = db.get(Department, department_id)
        if department is None or department.company_id != company_id:
            raise exceptions.NotFound(detail="Department not found")
    employee = Employee(
        company_id=company_id,
        department_id=department_id,
        employee_number=employee_number,
        national_id=national_id,
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=phone,
        position=position,
        salary=salary,
        employment_date=employment_date,
        status="ACTIVE",
    )
    db.add(employee)
    db.flush()
    return employee


def update_employee(
    db: Session,
    employee_id: int,
    *,
    company_id: int,
    department_id: int | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    position: str | None = None,
    salary: Decimal | None = None,
    employment_date: date | None = None,
    status: str | None = None,
) -> Employee:
    """Update an employee."""
    employee = get_employee(db, employee_id, company_id=company_id)
    if department_id is not None:
        department = db.get(Department, department_id)
        if department is None or department.company_id != company_id:
            raise exceptions.NotFound(detail="Department not found")
        employee.department_id = department_id
    if first_name is not None:
        employee.first_name = first_name
    if last_name is not None:
        employee.last_name = last_name
    if email is not None:
        employee.email = email
    if phone is not None:
        employee.phone = phone
    if position is not None:
        employee.position = position
    if salary is not None:
        employee.salary = salary
    if employment_date is not None:
        employee.employment_date = employment_date
    if status is not None:
        employee.status = status
    return employee


def delete_employee(db: Session, employee_id: int, *, company_id: int) -> None:
    """Delete an employee after enforcing company scope."""
    employee = get_employee(db, employee_id, company_id=company_id)
    db.delete(employee)
    db.flush()
