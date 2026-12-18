from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core import exceptions
from app.models.base import AttendanceStatus, LeaveStatus, PayrollStatus
from app.models.company import Employee
from app.models.hr import Attendance, LeaveRequest, Payroll


def _employee(db: Session, employee_id: int, *, company_id: int) -> Employee:
    employee = db.get(Employee, employee_id)
    if employee is None or employee.company_id != company_id:
        raise exceptions.NotFound(detail="Employee not found")
    return employee


def _current_employee(db: Session, *, user) -> Employee:
    if user.employee_id is None:
        raise exceptions.NotFound(detail="Employee profile not linked to this account")
    return _employee(db, user.employee_id, company_id=user.company_id)


def list_attendance(
    db: Session,
    *,
    company_id: int,
    employee_id: int | None = None,
    attendance_date: date | None = None,
    status: AttendanceStatus | None = None,
) -> list[Attendance]:
    query = db.query(Attendance).join(Employee, Employee.employee_id == Attendance.employee_id)
    query = query.filter(Employee.company_id == company_id)
    if employee_id is not None:
        query = query.filter(Attendance.employee_id == employee_id)
    if attendance_date is not None:
        query = query.filter(Attendance.attendance_date == attendance_date)
    if status is not None:
        query = query.filter(Attendance.status == status)
    return query.order_by(Attendance.attendance_date.desc(), Attendance.employee_id).all()


def create_attendance(
    db: Session,
    *,
    company_id: int,
    employee_id: int,
    attendance_date: date,
    check_in_time: datetime | None,
    check_out_time: datetime | None,
    status: AttendanceStatus,
    notes: str | None,
) -> Attendance:
    _employee(db, employee_id, company_id=company_id)
    row = Attendance(
        employee_id=employee_id,
        attendance_date=attendance_date,
        check_in_time=check_in_time,
        check_out_time=check_out_time,
        status=status,
        notes=notes,
    )
    db.add(row)
    db.flush()
    return row


def get_attendance(db: Session, attendance_id: int, *, company_id: int) -> Attendance:
    row = db.get(Attendance, attendance_id)
    if row is None:
        raise exceptions.NotFound(detail="Attendance record not found")
    _employee(db, row.employee_id, company_id=company_id)
    return row


def update_attendance(
    db: Session,
    attendance_id: int,
    *,
    company_id: int,
    check_in_time: datetime | None = None,
    check_out_time: datetime | None = None,
    status: AttendanceStatus | None = None,
    notes: str | None = None,
) -> Attendance:
    row = get_attendance(db, attendance_id, company_id=company_id)
    if check_in_time is not None:
        row.check_in_time = check_in_time
    if check_out_time is not None:
        row.check_out_time = check_out_time
    if status is not None:
        row.status = status
    if notes is not None:
        row.notes = notes
    return row


def delete_attendance(db: Session, attendance_id: int, *, company_id: int) -> None:
    db.delete(get_attendance(db, attendance_id, company_id=company_id))
    db.flush()


def check_in(db: Session, *, user, now: datetime | None = None) -> Attendance:
    employee = _current_employee(db, user=user)
    current = now or datetime.now(UTC)
    existing = (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == employee.employee_id,
            Attendance.attendance_date == current.date(),
        )
        .first()
    )
    if existing is not None:
        raise exceptions.Conflict(detail="Employee has already checked in today")
    row = Attendance(
        employee_id=employee.employee_id,
        attendance_date=current.date(),
        check_in_time=current,
        status=AttendanceStatus.PRESENT,
    )
    db.add(row)
    db.flush()
    return row


def check_out(db: Session, *, user, now: datetime | None = None) -> Attendance:
    employee = _current_employee(db, user=user)
    current = now or datetime.now(UTC)
    row = (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == employee.employee_id,
            Attendance.attendance_date == current.date(),
        )
        .first()
    )
    if row is None:
        raise exceptions.NotFound(detail="No check-in record found for today")
    if row.check_out_time is not None:
        raise exceptions.Conflict(detail="Employee has already checked out today")
    row.check_out_time = current
    return row


def list_leave(
    db: Session,
    *,
    company_id: int,
    employee_id: int | None = None,
    status: LeaveStatus | None = None,
) -> list[LeaveRequest]:
    query = db.query(LeaveRequest).join(Employee, Employee.employee_id == LeaveRequest.employee_id)
    query = query.filter(Employee.company_id == company_id)
    if employee_id is not None:
        query = query.filter(LeaveRequest.employee_id == employee_id)
    if status is not None:
        query = query.filter(LeaveRequest.status == status)
    return query.order_by(LeaveRequest.created_at.desc()).all()


def create_leave(
    db: Session,
    *,
    user,
    leave_type,
    start_date: date,
    end_date: date,
    reason: str,
) -> LeaveRequest:
    employee = _current_employee(db, user=user)
    if end_date < start_date:
        raise exceptions.BusinessRuleError(detail="End date cannot be before start date")
    row = LeaveRequest(
        employee_id=employee.employee_id,
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        reason=reason,
    )
    db.add(row)
    db.flush()
    return row


def get_leave(db: Session, leave_id: int, *, company_id: int) -> LeaveRequest:
    row = db.get(LeaveRequest, leave_id)
    if row is None:
        raise exceptions.NotFound(detail="Leave request not found")
    _employee(db, row.employee_id, company_id=company_id)
    return row


def review_leave(
    db: Session,
    leave_id: int,
    *,
    company_id: int,
    reviewer_id: int,
    status: LeaveStatus,
) -> LeaveRequest:
    if status not in {LeaveStatus.APPROVED, LeaveStatus.REJECTED}:
        raise exceptions.BusinessRuleError(detail="A leave request can only be approved or rejected")
    row = get_leave(db, leave_id, company_id=company_id)
    if row.status != LeaveStatus.PENDING:
        raise exceptions.Conflict(detail="Only pending leave requests can be reviewed")
    row.status = status
    row.reviewed_by = reviewer_id
    row.reviewed_at = datetime.now(UTC)
    return row


def cancel_leave(db: Session, leave_id: int, *, user) -> LeaveRequest:
    employee = _current_employee(db, user=user)
    row = db.get(LeaveRequest, leave_id)
    if row is None or row.employee_id != employee.employee_id:
        raise exceptions.NotFound(detail="Leave request not found")
    if row.status != LeaveStatus.PENDING:
        raise exceptions.Conflict(detail="Only pending leave requests can be cancelled")
    row.status = LeaveStatus.CANCELLED
    return row


def delete_leave(db: Session, leave_id: int, *, company_id: int) -> None:
    db.delete(get_leave(db, leave_id, company_id=company_id))
    db.flush()


def list_payroll(
    db: Session,
    *,
    company_id: int,
    employee_id: int | None = None,
    status: PayrollStatus | None = None,
) -> list[Payroll]:
    query = db.query(Payroll).join(Employee, Employee.employee_id == Payroll.employee_id)
    query = query.filter(Employee.company_id == company_id)
    if employee_id is not None:
        query = query.filter(Payroll.employee_id == employee_id)
    if status is not None:
        query = query.filter(Payroll.status == status)
    return query.order_by(Payroll.period_end.desc()).all()


def create_payroll(
    db: Session,
    *,
    company_id: int,
    employee_id: int,
    period_start: date,
    period_end: date,
    basic_salary: Decimal,
    allowances: Decimal,
    deductions: Decimal,
) -> Payroll:
    _employee(db, employee_id, company_id=company_id)
    if period_end < period_start:
        raise exceptions.BusinessRuleError(detail="Period end cannot be before period start")
    row = Payroll(
        employee_id=employee_id,
        period_start=period_start,
        period_end=period_end,
        basic_salary=basic_salary,
        allowances=allowances,
        deductions=deductions,
        net_salary=basic_salary + allowances - deductions,
    )
    db.add(row)
    db.flush()
    return row


def get_payroll(db: Session, payroll_id: int, *, company_id: int) -> Payroll:
    row = db.get(Payroll, payroll_id)
    if row is None:
        raise exceptions.NotFound(detail="Payroll record not found")
    _employee(db, row.employee_id, company_id=company_id)
    return row


def update_payroll(
    db: Session,
    payroll_id: int,
    *,
    company_id: int,
    basic_salary: Decimal | None = None,
    allowances: Decimal | None = None,
    deductions: Decimal | None = None,
    status: PayrollStatus | None = None,
) -> Payroll:
    row = get_payroll(db, payroll_id, company_id=company_id)
    if row.status == PayrollStatus.PAID:
        raise exceptions.Conflict(detail="Paid payroll records cannot be changed")
    if basic_salary is not None:
        row.basic_salary = basic_salary
    if allowances is not None:
        row.allowances = allowances
    if deductions is not None:
        row.deductions = deductions
    row.net_salary = row.basic_salary + row.allowances - row.deductions
    if status is not None:
        row.status = status
        if status == PayrollStatus.PAID:
            row.paid_at = datetime.now(UTC)
    return row


def delete_payroll(db: Session, payroll_id: int, *, company_id: int) -> None:
    row = get_payroll(db, payroll_id, company_id=company_id)
    if row.status == PayrollStatus.PAID:
        raise exceptions.Conflict(detail="Paid payroll records cannot be deleted")
    db.delete(row)
    db.flush()
