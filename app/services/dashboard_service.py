"""Dashboard aggregates for platform, company and employee scopes."""

from datetime import date
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.auth import UserAccount
from app.models.base import AttendanceStatus, LeaveStatus, PayrollStatus
from app.models.company import Company, Department, Employee
from app.models.hr import Attendance, LeaveRequest, Payroll


def _count(db: Session, model, *filters) -> int:
    return db.query(func.count()).select_from(model).filter(*filters).scalar() or 0


def get_dashboard(db: Session, *, scope: str, user: UserAccount) -> dict:
    if scope == "platform":
        if user.role is None or user.role.role_name != "SUPER_ADMIN":
            raise exceptions.Forbidden(detail="Super admin scope required")
        return {
            "scope": scope,
            "companies": _count(db, Company),
            "active_companies": _count(db, Company, Company.status == "ACTIVE"),
            "employees": _count(db, Employee),
            "users": _count(db, UserAccount),
        }

    if user.company_id is None:
        raise exceptions.Forbidden(detail="Company scope required")

    if scope == "admin":
        company_id = user.company_id
        today = date.today()
        return {
            "scope": scope,
            "employees": _count(db, Employee, Employee.company_id == company_id),
            "active_employees": _count(
                db,
                Employee,
                Employee.company_id == company_id,
                Employee.status == "ACTIVE",
            ),
            "departments": _count(db, Department, Department.company_id == company_id),
            "present_today": _count(
                db,
                Attendance,
                Attendance.employee_id.in_(
                    db.query(Employee.employee_id).filter(Employee.company_id == company_id)
                ),
                Attendance.attendance_date == today,
                Attendance.status.in_(
                    [AttendanceStatus.PRESENT, AttendanceStatus.LATE, AttendanceStatus.HALF_DAY]
                ),
            ),
            "pending_leave_requests": _count(
                db,
                LeaveRequest,
                LeaveRequest.employee_id.in_(
                    db.query(Employee.employee_id).filter(Employee.company_id == company_id)
                ),
                LeaveRequest.status == LeaveStatus.PENDING,
            ),
            "payroll_this_month": _count(
                db,
                Payroll,
                Payroll.employee_id.in_(
                    db.query(Employee.employee_id).filter(Employee.company_id == company_id)
                ),
                Payroll.period_start <= today,
                Payroll.period_end >= today,
                Payroll.status != PayrollStatus.PAID,
            ),
            "net_salary_this_month": db.query(func.coalesce(func.sum(Payroll.net_salary), 0))
            .join(Employee, Employee.employee_id == Payroll.employee_id)
            .filter(
                Employee.company_id == company_id,
                Payroll.period_start <= today,
                Payroll.period_end >= today,
            )
            .scalar()
            or Decimal("0"),
        }

    if scope == "employee":
        if user.employee_id is None:
            raise exceptions.NotFound(detail="Employee profile not linked to this account")
        employee = db.get(Employee, user.employee_id)
        if employee is None or employee.company_id != user.company_id:
            raise exceptions.NotFound(detail="Employee profile not found")
        today = date.today()
        return {
            "scope": scope,
            "employee_id": employee.employee_id,
            "attendance_today": db.query(Attendance)
            .filter(
                Attendance.employee_id == employee.employee_id,
                Attendance.attendance_date == today,
            )
            .first()
            is not None,
            "pending_leave_requests": _count(
                db,
                LeaveRequest,
                LeaveRequest.employee_id == employee.employee_id,
                LeaveRequest.status == LeaveStatus.PENDING,
            ),
            "approved_leave_requests": _count(
                db,
                LeaveRequest,
                LeaveRequest.employee_id == employee.employee_id,
                LeaveRequest.status == LeaveStatus.APPROVED,
            ),
            "latest_payroll": db.query(Payroll)
            .filter(Payroll.employee_id == employee.employee_id)
            .order_by(Payroll.period_end.desc())
            .first()
            .net_salary
            if db.query(Payroll)
            .filter(Payroll.employee_id == employee.employee_id)
            .order_by(Payroll.period_end.desc())
            .first()
            else Decimal("0"),
        }

    raise exceptions.BusinessRuleError(detail="Invalid dashboard scope")
