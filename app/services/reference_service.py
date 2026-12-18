"""Generic unique reference generators, e.g. LN-YYYYMMDD-XXXXXX / TX-... / PAY-..."""

import random
import string
from datetime import date

from sqlalchemy.orm import Session

from app.models.loan import Loan
from app.models.payment import FinancialTransaction, Payment

_LOAN_PREFIX = "LN"
_TX_PREFIX = "TX"
_PAY_PREFIX = "PAY"


def _suffix(length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(random.choices(alphabet, k=length))


def generate_loan_number(db: Session) -> str:
    """Generate a unique loan number: LN-YYYYMMDD-XXXXXX."""
    while True:
        value = f"{_LOAN_PREFIX}-{date.today():%Y%m%d}-{_suffix()}"
        if not db.query(Loan).filter(Loan.loan_number == value).first():
            return value


def generate_transaction_reference(db: Session, prefix: str = _TX_PREFIX) -> str:
    """Generate a unique financial / bank transaction reference: TX-..."""
    while True:
        value = f"{prefix}-{date.today().strftime('%Y%m%d')}-{_suffix()}"
        if not db.query(FinancialTransaction).filter(
            FinancialTransaction.transaction_reference == value
        ).first():
            return value


def generate_payment_reference(db: Session) -> str:
    """Generate a unique payment transaction reference: PAY-..."""
    while True:
        value = f"{_PAY_PREFIX}-{date.today().strftime('%Y%m%d')}-{_suffix()}"
        if not db.query(Payment).filter(
            Payment.transaction_reference == value
        ).first():
            return value
