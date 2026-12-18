"""Repayment schedule generation for an approved loan."""

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.models.base import ScheduleStatus
from app.models.loan import Loan, RepaymentSchedule

TWO_PLACES = Decimal("0.01")
ZERO = Decimal("0.00")


def _quantize(value: Decimal) -> Decimal:
    """Round a Decimal to 2 decimal places using ROUND_HALF_UP."""
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _add_months(base: date, months: int) -> date:
    """Add calendar months to a date."""
    month_index = base.month - 1 + months
    year = base.year + month_index // 12
    month = (month_index % 12) + 1
    day = min(base.day, [31, 29 if _is_leap(year) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])
    return date(year, month, day)


def _is_leap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def _due_date(start_date: date, term_unit: str, installment_number: int) -> date:
    """Compute the due date of an installment by stepping from the start date."""
    offset = installment_number - 1
    if term_unit == "DAY":
        return start_date + timedelta(days=offset)
    if term_unit == "WEEK":
        return start_date + timedelta(weeks=offset)
    if term_unit == "YEAR":
        return _add_months(start_date, offset * 12)
    if term_unit == "MONTH":
        return _add_months(start_date, offset)
    raise ValueError(f"Unsupported term unit: {term_unit}")


def generate_schedule(db: Session, *, loan: Loan, start_date: date) -> list[RepaymentSchedule]:
    """Generate equal installments over the loan term; the last absorbs rounding."""
    principal = Decimal(str(loan.principal_amount))
    interest = principal * (Decimal(str(loan.applied_interest_rate)) / Decimal(100))
    installments = loan.loan_term
    term_unit = str(loan.term_unit.value if hasattr(loan.term_unit, "value") else loan.term_unit)

    principal_share = _quantize(principal / Decimal(installments))
    interest_share = _quantize(interest / Decimal(installments))

    schedule: list[RepaymentSchedule] = []
    allocated_principal = ZERO
    allocated_interest = ZERO
    for number in range(1, installments + 1):
        due_date = _due_date(start_date, term_unit, number)
        principal_due = principal_share
        interest_due = interest_share
        if number == installments:
            principal_due = _quantize(principal - allocated_principal)
            interest_due = _quantize(interest - allocated_interest)
        total_due = _quantize(principal_due + interest_due)
        schedule.append(
            RepaymentSchedule(
                loan_id=loan.loan_id,
                installment_number=number,
                due_date=due_date,
                principal_due=principal_due,
                interest_due=interest_due,
                total_due=total_due,
                amount_paid=ZERO,
                remaining_amount=total_due,
                status=ScheduleStatus.PENDING,
            )
        )
        allocated_principal += principal_due
        allocated_interest += interest_due

    for row in schedule:
        db.add(row)
    db.flush()
    return schedule
