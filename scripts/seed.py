"""Seed the database with demo data.

Every application table gets at least three rows (the role and collateral-type
catalogues are filled from the shared reference seed). The script is safe to
run on a fresh database and will refuse to touch a database that already has
company data unless ``--reset`` is passed.

Usage (from the ``backend`` directory)::

    python -m scripts.seed
    python -m scripts.seed --reset

All seeded users share the password ``Password123!`` and the transaction PIN
``1234``. The first company is ``Alpha Lending Ltd`` and contains the three
members and their loans.
"""

import argparse
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

import app.models  # noqa: F401  (loads every model so Base.metadata knows all tables)
from app.core.security import hash_password
from app.db.bootstrap import install_triggers, seed_reference_data
from app.db.database import Base, SessionLocal, engine
from app.models.auth import AuditLog, Role, TransactionPin, UserAccount
from app.models.base import (
    ApplicationStatus,
    BankAccountStatus,
    CollateralStatus,
    CompanyStatus,
    Decision,
    DeliveryStatus,
    Direction,
    EntityStatus,
    LoanStatus,
    PaymentMethodType,
    PaymentStatus,
    PenaltyStatus,
    RiskLevel,
    ScheduleStatus,
    TermUnit,
    TransactionStatus,
    TransactionType,
    UserStatus,
)
from app.models.broadcast import BroadcastMessage, BroadcastRecipient
from app.models.company import (
    BankAccount,
    Company,
    CompanyLoanRule,
    Department,
    Employee,
    Member,
)
from app.models.credit import CreditScore, CreditScoreHistory
from app.models.loan import (
    Collateral,
    CollateralType,
    Loan,
    LoanApplication,
    LoanApproval,
    LoanStatusHistory,
    Penalty,
    RepaymentSchedule,
)
from app.models.payment import (
    BankTransaction,
    FinancialTransaction,
    Payment,
    PaymentMethod,
)
from app.services.pin_service import hash_pin

SEED_PASSWORD = "Password123!"
SEED_PIN = "1234"
TODAY = date.today()
NOW = datetime.now(UTC)

# Tables owned by the demo data. Reference tables (role, collateral_type) are
# intentionally kept: they are managed by the bootstrap seed.
DATA_TABLES = (
    "broadcast_recipient",
    "broadcast_message",
    "audit_log",
    "transaction_pin",
    "credit_score_history",
    "credit_score",
    "bank_transaction",
    "financial_transaction",
    "payment",
    "payment_method",
    "penalty",
    "repayment_schedule",
    "loan_status_history",
    "loan",
    "loan_approval",
    "collateral",
    "loan_application",
    "company_loan_rule",
    "bank_account",
    "member",
    "user_account",
    "employee",
    "department",
    "company",
)


def _truncate_data(connection) -> None:
    """Delete every demo-owned row and restart the identity sequences."""
    tables = ", ".join(f'"{name}"' for name in DATA_TABLES)
    connection.execute(text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))


def _table_counts(db: Session) -> dict[str, int]:
    """Return the row count of every table known to the models."""
    counts: dict[str, int] = {}
    for table in Base.metadata.sorted_tables:
        count = db.execute(text(f'SELECT count(*) FROM "{table.name}"')).scalar_one()
        counts[table.name] = int(count)
    return counts


def _seed(db: Session) -> None:
    """Insert the demo dataset inside the caller's transaction."""
    roles = {role.role_name: role for role in db.query(Role).all()}
    collateral_types = {
        collateral_type.type_name: collateral_type
        for collateral_type in db.query(CollateralType).all()
    }
    missing_roles = {"SUPER_ADMIN", "ADMIN", "FINANCE", "MEMBER"} - roles.keys()
    if missing_roles:
        raise RuntimeError(f"Missing roles: {sorted(missing_roles)}")

    # ---------------------------------------------------------- platform admin
    super_admin = UserAccount(
        company_id=None,
        role_id=roles["SUPER_ADMIN"].role_id,
        national_id="SEED-NID-SUPER",
        username="seed_superadmin",
        email="superadmin@seed.example.com",
        password_hash=hash_password(SEED_PASSWORD),
        status=UserStatus.ACTIVE,
        last_login=NOW,
    )
    db.add(super_admin)
    db.flush()

    # --------------------------------------------------------------- companies
    companies = [
        Company(
            company_name="Alpha Lending Ltd",
            registration_number="SEED-CO-001",
            registration_certificate="seed/alpha-certificate.pdf",
            phone="+250780000001",
            email="alpha@seed.example.com",
            address="Kigali, Rwanda",
            status=CompanyStatus.ACTIVE,
            approved_by=super_admin.user_id,
        ),
        Company(
            company_name="Beta Finance Ltd",
            registration_number="SEED-CO-002",
            registration_certificate="seed/beta-certificate.pdf",
            phone="+250780000002",
            email="beta@seed.example.com",
            address="Musanze, Rwanda",
            status=CompanyStatus.ACTIVE,
            approved_by=super_admin.user_id,
        ),
        Company(
            company_name="Gamma Capital Ltd",
            registration_number="SEED-CO-003",
            registration_certificate="seed/gamma-certificate.pdf",
            phone="+250780000003",
            email="gamma@seed.example.com",
            address="Huye, Rwanda",
            status=CompanyStatus.ACTIVE,
            approved_by=super_admin.user_id,
        ),
    ]
    db.add_all(companies)
    db.flush()

    # ------------------------------------------------------ departments / staff
    department_names = ("Operations", "Credit", "Finance")
    departments = [
        Department(
            company_id=company.company_id,
            department_name=department_names[index],
            description=f"{department_names[index]} department of {company.company_name}",
        )
        for index, company in enumerate(companies)
    ]
    db.add_all(departments)
    db.flush()

    employee_names = (
        ("Eric", "Habimana"),
        ("Diane", "Mukamana"),
        ("Patrick", "Nshimiyimana"),
    )
    employees = [
        Employee(
            company_id=company.company_id,
            department_id=departments[index].department_id,
            employee_number=f"SEED-EMP-{index + 1:03d}",
            national_id=f"SEED-EMP-NID-{index + 1:03d}",
            first_name=employee_names[index][0],
            last_name=employee_names[index][1],
            email=f"employee{index + 1}@seed.example.com",
            phone=f"+25078810000{index + 1}",
            position="Loan Officer",
            salary=Decimal("850000.00"),
            employment_date=TODAY - timedelta(days=365),
            status=EntityStatus.ACTIVE,
        )
        for index, company in enumerate(companies)
    ]
    db.add_all(employees)
    db.flush()

    # ------------------------------------------------------------------- users
    admins = [
        UserAccount(
            company_id=company.company_id,
            role_id=roles["ADMIN"].role_id,
            national_id=f"SEED-ADMIN-NID-{index + 1:03d}",
            username=f"seed_admin_{index + 1}",
            email=f"admin{index + 1}@seed.example.com",
            password_hash=hash_password(SEED_PASSWORD),
            status=UserStatus.ACTIVE,
            last_login=NOW,
        )
        for index, company in enumerate(companies)
    ]
    finance_users = [
        UserAccount(
            company_id=company.company_id,
            employee_id=employees[index].employee_id,
            role_id=roles["FINANCE"].role_id,
            national_id=f"SEED-FIN-NID-{index + 1:03d}",
            username=f"seed_finance_{index + 1}",
            email=f"finance{index + 1}@seed.example.com",
            password_hash=hash_password(SEED_PASSWORD),
            status=UserStatus.ACTIVE,
            last_login=NOW,
        )
        for index, company in enumerate(companies)
    ]
    db.add_all(admins + finance_users)
    db.flush()

    member_names = ("Alice Uwase", "Bob Mugisha", "Claire Ingabire")
    member_users = [
        UserAccount(
            company_id=companies[0].company_id,
            role_id=roles["MEMBER"].role_id,
            national_id=f"SEED-MEMBER-NID-{index + 1:03d}",
            username=f"seed_member_{index + 1}",
            email=f"member{index + 1}@seed.example.com",
            password_hash=hash_password(SEED_PASSWORD),
            status=UserStatus.ACTIVE,
            last_login=NOW,
        )
        for index in range(3)
    ]
    db.add_all(member_users)
    db.flush()

    members = [
        Member(
            user_id=member_users[index].user_id,
            company_id=companies[0].company_id,
            national_id=f"SEED-MEMBER-PROFILE-{index + 1:03d}",
            full_name=member_names[index],
            phone=f"+25078820000{index + 1}",
            address="Kigali, Rwanda",
            status=EntityStatus.ACTIVE,
        )
        for index in range(3)
    ]
    db.add_all(members)
    db.flush()

    # ------------------------------------------------------------ bank accounts
    bank_accounts = [
        BankAccount(
            company_id=companies[index].company_id,
            bank_name=("Bank of Kigali", "Equity Bank", "I&M Bank")[index],
            account_name=f"{companies[index].company_name} collections",
            account_number=f"SEED-ACC-{index + 1:03d}",
            currency="RWF",
            current_balance=(
                Decimal("10000000.00") if index == 0 else Decimal("5000000.00")
            ),
            status=BankAccountStatus.ACTIVE,
        )
        for index in range(3)
    ]
    db.add_all(bank_accounts)
    db.flush()

    # -------------------------------------------------------------- loan rules
    loan_rules = [
        CompanyLoanRule(
            company_id=companies[index].company_id,
            set_by_admin=admins[index].user_id,
            interest_rate_pct=Decimal("12.5000"),
            punishment_interest_pct=Decimal("2.0000"),
            loan_guidelines=(
                "Collateral is mandatory. Repay on time to protect your credit score."
            ),
            payment_bank_account_id=bank_accounts[index].bank_account_id,
            min_loan_amount=Decimal("100000.00"),
            max_loan_amount=Decimal("5000000.00"),
        )
        for index in range(3)
    ]
    db.add_all(loan_rules)
    db.flush()

    # ------------------------------------------------------- loan applications
    requested_amounts = (
        Decimal("1500000.00"),
        Decimal("2000000.00"),
        Decimal("2500000.00"),
    )
    purposes = (
        "Working capital for a retail shop",
        "Purchase of a delivery motorcycle",
        "Expansion of a tailoring business",
    )
    applications = [
        LoanApplication(
            company_id=companies[0].company_id,
            member_id=members[index].member_id,
            requested_amount=requested_amounts[index],
            purpose=purposes[index],
            status=ApplicationStatus.APPROVED,
            reviewed_by=finance_users[0].user_id,
            reviewed_at=NOW - timedelta(days=70 - index * 10),
        )
        for index in range(3)
    ]
    db.add_all(applications)
    db.flush()

    # ---------------------------------------------------------------- collateral
    collateral_type_names = ("Land", "House", "Vehicle")
    collateral_descriptions = (
        "Residential plot with a land title",
        "Three-bedroom house in Kigali",
        "Delivery motorcycle in good condition",
    )
    collaterals = [
        Collateral(
            application_id=applications[index].application_id,
            collateral_type_id=collateral_types[
                collateral_type_names[index]
            ].collateral_type_id,
            description=collateral_descriptions[index],
            estimated_value=requested_amounts[index] * 2,
            ownership_document=f"seed/collateral-{index + 1}.pdf",
            condition_desc="Good condition",
            status=CollateralStatus.VERIFIED,
        )
        for index in range(3)
    ]
    db.add_all(collaterals)
    db.flush()

    # ------------------------------------------------------------ loan approvals
    approvals = [
        LoanApproval(
            application_id=applications[index].application_id,
            approved_by=finance_users[0].user_id,
            decision=Decision.APPROVED,
            approved_amount=requested_amounts[index],
            reason="Approved after collateral verification",
        )
        for index in range(3)
    ]
    db.add_all(approvals)
    db.flush()

    # --------------------------------------------------------------------- loans
    loan_statuses = (
        LoanStatus.PARTIALLY_PAID,
        LoanStatus.PARTIALLY_PAID,
        LoanStatus.OVERDUE,
    )
    start_dates = (
        TODAY - timedelta(days=60),
        TODAY - timedelta(days=30),
        TODAY - timedelta(days=90),
    )
    maturity_dates = (
        TODAY + timedelta(days=30),
        TODAY + timedelta(days=60),
        TODAY,
    )
    total_repayables = (
        Decimal("1687500.00"),
        Decimal("2250000.00"),
        Decimal("2812500.00"),
    )
    loans = [
        Loan(
            company_id=companies[0].company_id,
            application_id=applications[index].application_id,
            member_id=members[index].member_id,
            loan_number=f"LN-SEED-{index + 1:04d}",
            principal_amount=requested_amounts[index],
            applied_interest_rate=Decimal("12.5000"),
            total_repayable=total_repayables[index],
            loan_term=3,
            term_unit=TermUnit.MONTH,
            start_date=start_dates[index],
            maturity_date=maturity_dates[index],
            status=loan_statuses[index],
        )
        for index in range(3)
    ]
    db.add_all(loans)
    db.flush()

    # ------------------------------------------------------ repayment schedules
    principal_parts = (
        (Decimal("500000.00"), Decimal("500000.00"), Decimal("500000.00")),
        (
            Decimal("666666.66"),
            Decimal("666666.67"),
            Decimal("666666.67"),
        ),
        (
            Decimal("833333.33"),
            Decimal("833333.33"),
            Decimal("833333.34"),
        ),
    )
    interest_parts = (
        (Decimal("62500.00"), Decimal("62500.00"), Decimal("62500.00")),
        (
            Decimal("83333.34"),
            Decimal("83333.33"),
            Decimal("83333.33"),
        ),
        (
            Decimal("104166.67"),
            Decimal("104166.67"),
            Decimal("104166.66"),
        ),
    )
    due_dates = (
        (
            TODAY - timedelta(days=30),
            TODAY,
            TODAY + timedelta(days=30),
        ),
        (
            TODAY - timedelta(days=10),
            TODAY + timedelta(days=20),
            TODAY + timedelta(days=50),
        ),
        (
            TODAY - timedelta(days=60),
            TODAY + timedelta(days=10),
            TODAY + timedelta(days=40),
        ),
    )
    schedule_statuses = (
        (ScheduleStatus.PAID, ScheduleStatus.PENDING, ScheduleStatus.PENDING),
        (ScheduleStatus.PAID, ScheduleStatus.PENDING, ScheduleStatus.PENDING),
        (ScheduleStatus.OVERDUE, ScheduleStatus.PENDING, ScheduleStatus.PENDING),
    )
    paid_amounts = (
        (Decimal("562500.00"), Decimal("0.00"), Decimal("0.00")),
        (Decimal("750000.00"), Decimal("0.00"), Decimal("0.00")),
        (Decimal("0.00"), Decimal("0.00"), Decimal("0.00")),
    )

    schedules_by_loan: list[list[RepaymentSchedule]] = []
    for loan_index, loan in enumerate(loans):
        schedules: list[RepaymentSchedule] = []
        for installment in range(3):
            principal_due = principal_parts[loan_index][installment]
            interest_due = interest_parts[loan_index][installment]
            total_due = principal_due + interest_due
            paid = paid_amounts[loan_index][installment]
            schedules.append(
                RepaymentSchedule(
                    loan_id=loan.loan_id,
                    installment_number=installment + 1,
                    due_date=due_dates[loan_index][installment],
                    principal_due=principal_due,
                    interest_due=interest_due,
                    total_due=total_due,
                    amount_paid=paid,
                    remaining_amount=total_due - paid,
                    status=schedule_statuses[loan_index][installment],
                )
            )
        schedules_by_loan.append(schedules)
        db.add_all(schedules)
    db.flush()

    # ------------------------------------------------------------------ penalties
    penalties = [
        Penalty(
            loan_id=loans[2].loan_id,
            schedule_id=schedules_by_loan[2][0].schedule_id,
            amount=Decimal("10000.00"),
            reason="Late payment fee",
            applied_date=TODAY - timedelta(days=20),
            status=PenaltyStatus.UNPAID,
        ),
        Penalty(
            loan_id=loans[2].loan_id,
            schedule_id=schedules_by_loan[2][0].schedule_id,
            amount=Decimal("15000.00"),
            reason="Collection fee",
            applied_date=TODAY - timedelta(days=10),
            status=PenaltyStatus.UNPAID,
        ),
        Penalty(
            loan_id=loans[2].loan_id,
            schedule_id=schedules_by_loan[2][0].schedule_id,
            amount=Decimal("20000.00"),
            reason="Processing fee",
            applied_date=TODAY - timedelta(days=5),
            status=PenaltyStatus.UNPAID,
        ),
    ]
    db.add_all(penalties)
    db.flush()

    # -------------------------------------------------------- loan status history
    status_history = [
        LoanStatusHistory(
            loan_id=loans[0].loan_id,
            old_status=LoanStatus.APPROVED.value,
            new_status=LoanStatus.PARTIALLY_PAID.value,
            changed_by=finance_users[0].user_id,
            reason="First installment paid",
        ),
        LoanStatusHistory(
            loan_id=loans[1].loan_id,
            old_status=LoanStatus.APPROVED.value,
            new_status=LoanStatus.PARTIALLY_PAID.value,
            changed_by=finance_users[0].user_id,
            reason="First installment paid",
        ),
        LoanStatusHistory(
            loan_id=loans[2].loan_id,
            old_status=LoanStatus.ACTIVE.value,
            new_status=LoanStatus.OVERDUE.value,
            changed_by=finance_users[0].user_id,
            reason="Installment overdue",
        ),
    ]
    db.add_all(status_history)
    db.flush()

    # ----------------------------------------------------------- payment methods
    payment_methods = [
        PaymentMethod(
            user_id=member_users[index].user_id,
            method_type=(
                PaymentMethodType.MOBILE_MONEY,
                PaymentMethodType.BANK_ACCOUNT,
                PaymentMethodType.CASH,
            )[index],
            account_reference=f"SEED-PAYMENT-REF-{index + 1:03d}",
            is_default=True,
        )
        for index in range(3)
    ]
    db.add_all(payment_methods)
    db.flush()

    # ------------------------------------------------------------------- payments
    payments = [
        Payment(
            loan_id=loans[0].loan_id,
            schedule_id=schedules_by_loan[0][0].schedule_id,
            member_id=members[0].member_id,
            payment_method_id=payment_methods[0].payment_method_id,
            amount=Decimal("562500.00"),
            proof_document="seed/payments/payment-1.pdf",
            status=PaymentStatus.APPROVED,
            approved_by=finance_users[0].user_id,
            payment_date=NOW - timedelta(days=20),
            transaction_reference="PAY-SEED-0001",
        ),
        Payment(
            loan_id=loans[1].loan_id,
            schedule_id=schedules_by_loan[1][0].schedule_id,
            member_id=members[1].member_id,
            payment_method_id=payment_methods[1].payment_method_id,
            amount=Decimal("750000.00"),
            proof_document="seed/payments/payment-2.pdf",
            status=PaymentStatus.APPROVED,
            approved_by=finance_users[0].user_id,
            payment_date=NOW - timedelta(days=5),
            transaction_reference="PAY-SEED-0002",
        ),
        Payment(
            loan_id=loans[2].loan_id,
            schedule_id=schedules_by_loan[2][0].schedule_id,
            member_id=members[2].member_id,
            payment_method_id=payment_methods[2].payment_method_id,
            amount=Decimal("937500.00"),
            proof_document="seed/payments/payment-3.pdf",
            status=PaymentStatus.PENDING,
            payment_date=NOW - timedelta(days=2),
            transaction_reference="PAY-SEED-0003",
        ),
    ]
    db.add_all(payments)
    db.flush()

    # ----------------------------------------------------- financial transactions
    financial_transactions = [
        FinancialTransaction(
            loan_id=loans[0].loan_id,
            bank_account_id=bank_accounts[0].bank_account_id,
            initiated_by=finance_users[0].user_id,
            approved_by=admins[0].user_id,
            transaction_type=TransactionType.LOAN_DISBURSEMENT,
            direction=Direction.DEBIT,
            amount=Decimal("1500000.00"),
            transaction_reference="TX-SEED-0001",
            status=TransactionStatus.COMPLETED,
            reason="Loan disbursement for LN-SEED-0001",
            initiated_at=NOW - timedelta(days=60),
            approved_at=NOW - timedelta(days=60),
            completed_at=NOW - timedelta(days=60),
        ),
        FinancialTransaction(
            loan_id=loans[0].loan_id,
            bank_account_id=bank_accounts[0].bank_account_id,
            initiated_by=finance_users[0].user_id,
            approved_by=admins[0].user_id,
            transaction_type=TransactionType.LOAN_REPAYMENT,
            direction=Direction.CREDIT,
            amount=Decimal("562500.00"),
            transaction_reference="TX-SEED-0002",
            status=TransactionStatus.COMPLETED,
            reason="Repayment for LN-SEED-0001",
            initiated_at=NOW - timedelta(days=20),
            approved_at=NOW - timedelta(days=20),
            completed_at=NOW - timedelta(days=20),
        ),
        FinancialTransaction(
            loan_id=loans[2].loan_id,
            bank_account_id=bank_accounts[0].bank_account_id,
            initiated_by=finance_users[0].user_id,
            approved_by=admins[0].user_id,
            transaction_type=TransactionType.PENALTY_PAYMENT,
            direction=Direction.CREDIT,
            amount=Decimal("25000.00"),
            transaction_reference="TX-SEED-0003",
            status=TransactionStatus.COMPLETED,
            reason="Penalty payment for LN-SEED-0003",
            initiated_at=NOW - timedelta(days=2),
            approved_at=NOW - timedelta(days=2),
            completed_at=NOW - timedelta(days=2),
        ),
    ]
    db.add_all(financial_transactions)
    db.flush()

    # --------------------------------------------------------- bank transactions
    # balance_before / balance_after are overwritten by the database trigger.
    bank_transactions = [
        BankTransaction(
            bank_account_id=bank_accounts[0].bank_account_id,
            financial_transaction_id=financial_transactions[0].transaction_id,
            transaction_type=TransactionType.LOAN_DISBURSEMENT.value,
            direction=Direction.DEBIT,
            amount=Decimal("1500000.00"),
            balance_before=Decimal("0.00"),
            balance_after=Decimal("0.00"),
            transaction_reference="BTX-SEED-0001",
            transaction_date=NOW - timedelta(days=60),
            description="Disbursement for LN-SEED-0001",
        ),
        BankTransaction(
            bank_account_id=bank_accounts[0].bank_account_id,
            financial_transaction_id=financial_transactions[1].transaction_id,
            transaction_type=TransactionType.LOAN_REPAYMENT.value,
            direction=Direction.CREDIT,
            amount=Decimal("562500.00"),
            balance_before=Decimal("0.00"),
            balance_after=Decimal("0.00"),
            transaction_reference="BTX-SEED-0002",
            transaction_date=NOW - timedelta(days=20),
            description="Repayment for LN-SEED-0001",
        ),
        BankTransaction(
            bank_account_id=bank_accounts[0].bank_account_id,
            financial_transaction_id=financial_transactions[2].transaction_id,
            transaction_type=TransactionType.PENALTY_PAYMENT.value,
            direction=Direction.CREDIT,
            amount=Decimal("25000.00"),
            balance_before=Decimal("0.00"),
            balance_after=Decimal("0.00"),
            transaction_reference="BTX-SEED-0003",
            transaction_date=NOW - timedelta(days=2),
            description="Penalty payment for LN-SEED-0003",
        ),
    ]
    db.add_all(bank_transactions)
    db.flush()

    # --------------------------------------------------------------- credit score
    scores = (720, 560, 320)
    risk_levels = (RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.VERY_HIGH)
    score_reasons = (
        "On-time repayments",
        "First installment paid",
        "Overdue installments and penalties",
    )
    credit_scores = [
        CreditScore(
            member_id=members[index].member_id,
            score=scores[index],
            risk_level=risk_levels[index],
        )
        for index in range(3)
    ]
    db.add_all(credit_scores)
    db.flush()

    credit_history = [
        CreditScoreHistory(
            member_id=members[index].member_id,
            loan_id=loans[index].loan_id,
            previous_score=500,
            score=scores[index],
            score_change=scores[index] - 500,
            reason=score_reasons[index],
        )
        for index in range(3)
    ]
    db.add_all(credit_history)
    db.flush()

    # ------------------------------------------------------------ transaction PIN
    pin_hash = hash_pin(SEED_PIN)
    all_users = [super_admin, *admins, *finance_users, *member_users]
    pins = [
        TransactionPin(
            user_id=user.user_id,
            pin_hash=pin_hash,
            failed_attempts=0,
            locked_until=None,
        )
        for user in all_users
    ]
    db.add_all(pins)
    db.flush()

    # ----------------------------------------------------------------- audit logs
    audit_logs = [
        AuditLog(
            user_id=admins[0].user_id,
            action="company_created",
            table_name="company",
            record_id=companies[0].company_id,
            description="Seeded company Alpha Lending Ltd",
            ip_address="127.0.0.1",
        ),
        AuditLog(
            user_id=finance_users[0].user_id,
            action="loan_approved",
            table_name="loan_application",
            record_id=applications[0].application_id,
            description="Approved loan application for Alice Uwase",
            ip_address="127.0.0.1",
        ),
        AuditLog(
            user_id=finance_users[0].user_id,
            action="payment_approved",
            table_name="payment",
            record_id=payments[0].payment_id,
            description="Approved repayment PAY-SEED-0001",
            ip_address="127.0.0.1",
        ),
    ]
    db.add_all(audit_logs)
    db.flush()

    # ---------------------------------------------------------------- broadcasts
    broadcasts = [
        BroadcastMessage(
            company_id=companies[0].company_id,
            created_by=admins[0].user_id,
            title="Welcome to Alpha Lending",
            message="Your loan portal is ready. Remember to repay on time.",
            sent_at=NOW - timedelta(days=10),
        ),
        BroadcastMessage(
            company_id=companies[1].company_id,
            created_by=admins[1].user_id,
            title="Beta Finance update",
            message="The monthly finance review meeting is on Friday.",
            sent_at=NOW - timedelta(days=5),
        ),
        BroadcastMessage(
            company_id=companies[2].company_id,
            created_by=admins[2].user_id,
            title="Gamma Capital notice",
            message="New loan guidelines take effect next week.",
            scheduled_at=NOW + timedelta(days=7),
        ),
    ]
    db.add_all(broadcasts)
    db.flush()

    broadcast_recipients = [
        BroadcastRecipient(
            broadcast_id=broadcasts[0].broadcast_id,
            user_id=member_users[0].user_id,
            delivery_status=DeliveryStatus.READ,
            sent_at=NOW - timedelta(days=10),
        ),
        BroadcastRecipient(
            broadcast_id=broadcasts[0].broadcast_id,
            user_id=member_users[1].user_id,
            delivery_status=DeliveryStatus.SENT,
            sent_at=NOW - timedelta(days=10),
        ),
        BroadcastRecipient(
            broadcast_id=broadcasts[0].broadcast_id,
            user_id=member_users[2].user_id,
            delivery_status=DeliveryStatus.PENDING,
        ),
        BroadcastRecipient(
            broadcast_id=broadcasts[1].broadcast_id,
            user_id=finance_users[1].user_id,
            delivery_status=DeliveryStatus.SENT,
            sent_at=NOW - timedelta(days=5),
        ),
        BroadcastRecipient(
            broadcast_id=broadcasts[2].broadcast_id,
            user_id=finance_users[2].user_id,
            delivery_status=DeliveryStatus.PENDING,
        ),
    ]
    db.add_all(broadcast_recipients)
    db.flush()


def seed_database(*, reset: bool = False) -> dict[str, int] | None:
    """Create the schema if needed, then seed the demo dataset.

    Returns the row count per table, or ``None`` when the database already
    contains company data and ``reset`` was not requested.
    """
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        install_triggers(connection)
        seed_reference_data(connection)
        if reset:
            _truncate_data(connection)

    with SessionLocal() as db:
        try:
            if not reset and db.query(Company).count() > 0:
                return None
            _seed(db)
            db.commit()
            return _table_counts(db)
        except Exception:
            db.rollback()
            raise


def main() -> None:
    """Parse CLI arguments and run the seed."""
    parser = argparse.ArgumentParser(description="Seed the Money Landing API database.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing demo data (and all company data) before seeding.",
    )
    args = parser.parse_args()

    counts = seed_database(reset=args.reset)
    if counts is None:
        print(
            "Database already contains company data. "
            "Run with --reset to wipe it and seed the demo dataset."
        )
        return

    print("Seed complete. Row counts per table:")
    for table_name, count in counts.items():
        print(f"  {table_name:24} {count:>4}")


if __name__ == "__main__":
    main()
