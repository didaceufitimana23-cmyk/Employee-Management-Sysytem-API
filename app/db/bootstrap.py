"""Database bootstrap helpers: business-rule triggers and reference data.

These statements are shared by the Alembic migration and by
``scripts/create_tables.py`` so that both paths install the exact same
database-enforced business rules.
"""

from sqlalchemy import Connection, inspect, text

UPDATED_AT_TABLES = (
    "company",
    "bank_account",
    "employee",
    "user_account",
    "company_loan_rule",
    "transaction_pin",
    "credit_score",
    "loan_application",
    "loan",
    "attendance",
    "leave_request",
    "payroll",
)

ROLE_SEED = (
    ("SUPER_ADMIN", "Platform super administrator"),
    ("ADMIN", "Company administrator"),
    ("HR", "Human resources manager"),
    ("EMPLOYEE", "Company employee"),
)

COLLATERAL_TYPE_SEED = (
    ("Land", "Land title or plot"),
    ("House", "Residential or commercial building"),
    ("Vehicle", "Car, motorcycle or truck"),
    ("Equipment", "Machinery or business equipment"),
    ("Savings", "Savings or fixed deposit"),
    ("Other", "Any other accepted collateral"),
)

# --------------------------------------------------------------------- triggers
TRIGGER_FUNCTIONS = (
    """
    CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
    BEGIN
        NEW.updated_at = now();
        RETURN NEW;
    END;
    $$ LANGUAGE plpgsql;
    """,
    """
    CREATE OR REPLACE FUNCTION bank_transaction_apply() RETURNS trigger AS $$
    DECLARE
        account_balance numeric(18, 2);
    BEGIN
        SELECT current_balance INTO account_balance
        FROM bank_account
        WHERE bank_account_id = NEW.bank_account_id
        FOR UPDATE;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Bank account % not found', NEW.bank_account_id;
        END IF;

        NEW.balance_before := account_balance;

        IF NEW.direction = 'DEBIT' THEN
            IF NEW.amount > account_balance THEN
                RAISE EXCEPTION 'Insufficient bank account balance';
            END IF;
            NEW.balance_after := account_balance - NEW.amount;
        ELSIF NEW.direction = 'CREDIT' THEN
            NEW.balance_after := account_balance + NEW.amount;
        ELSE
            RAISE EXCEPTION 'Unsupported transaction direction %', NEW.direction;
        END IF;

        UPDATE bank_account
        SET current_balance = NEW.balance_after
        WHERE bank_account_id = NEW.bank_account_id;

        RETURN NEW;
    END;
    $$ LANGUAGE plpgsql;
    """,
    """
    CREATE OR REPLACE FUNCTION financial_transaction_require_finance() RETURNS trigger AS $$
    DECLARE
        initiator_role text;
    BEGIN
        SELECT r.role_name INTO initiator_role
        FROM user_account u
        JOIN role r ON r.role_id = u.role_id
        WHERE u.user_id = NEW.initiated_by;

        IF initiator_role IS NULL THEN
            RAISE EXCEPTION 'Initiator user not found';
        END IF;

        IF initiator_role <> 'FINANCE' THEN
            RAISE EXCEPTION 'Financial transactions must be initiated by a FINANCE user';
        END IF;

        RETURN NEW;
    END;
    $$ LANGUAGE plpgsql;
    """,
    """
    CREATE OR REPLACE FUNCTION loan_application_single_open() RETURNS trigger AS $$
    BEGIN
        IF EXISTS (
            SELECT 1 FROM loan_application
            WHERE member_id = NEW.member_id
              AND status IN ('PENDING', 'UNDER_REVIEW', 'APPROVED')
        ) THEN
            RAISE EXCEPTION 'Member already has an open loan application';
        END IF;

        IF EXISTS (
            SELECT 1 FROM loan
            WHERE member_id = NEW.member_id
              AND status IN ('APPROVED', 'ACTIVE', 'PARTIALLY_PAID', 'OVERDUE', 'DEFAULTED')
        ) THEN
            RAISE EXCEPTION 'Member already has an open loan';
        END IF;

        RETURN NEW;
    END;
    $$ LANGUAGE plpgsql;
    """,
    """
    CREATE OR REPLACE FUNCTION loan_approval_require_collateral() RETURNS trigger AS $$
    BEGIN
        IF NEW.decision = 'APPROVED' THEN
            IF NOT EXISTS (
                SELECT 1 FROM collateral
                WHERE application_id = NEW.application_id
                  AND status = 'VERIFIED'
            ) THEN
                RAISE EXCEPTION 'At least one verified collateral is required';
            END IF;
        END IF;
        RETURN NEW;
    END;
    $$ LANGUAGE plpgsql;
    """,
)

TRIGGERS = (
    (
        "bank_transaction",
        "trg_bank_transaction_apply",
        "BEFORE INSERT",
        "bank_transaction_apply",
    ),
    (
        "financial_transaction",
        "trg_financial_transaction_require_finance",
        "BEFORE INSERT",
        "financial_transaction_require_finance",
    ),
    (
        "loan_application",
        "trg_loan_application_single_open",
        "BEFORE INSERT",
        "loan_application_single_open",
    ),
    (
        "loan_approval",
        "trg_loan_approval_require_collateral",
        "BEFORE INSERT",
        "loan_approval_require_collateral",
    ),
) + tuple(
    (table, f"trg_{table}_updated_at", "BEFORE UPDATE", "set_updated_at")
    for table in UPDATED_AT_TABLES
)


def install_triggers(connection: Connection) -> None:
    """Create (or replace) the business-rule trigger functions and triggers."""
    inspector = inspect(connection)
    for statement in TRIGGER_FUNCTIONS:
        connection.execute(text(statement))
    for table, trigger_name, timing, function_name in TRIGGERS:
        if not inspector.has_table(table):
            continue
        connection.execute(text(f'DROP TRIGGER IF EXISTS {trigger_name} ON "{table}"'))
        connection.execute(
            text(
                f'CREATE TRIGGER {trigger_name} {timing} ON "{table}" '
                f"FOR EACH ROW EXECUTE FUNCTION {function_name}()"
            )
        )


def drop_triggers(connection: Connection) -> None:
    """Drop every trigger installed by :func:`install_triggers`."""
    for table, trigger_name, _timing, _function_name in TRIGGERS:
        connection.execute(text(f'DROP TRIGGER IF EXISTS {trigger_name} ON "{table}"'))
    for function_name in (
        "set_updated_at",
        "bank_transaction_apply",
        "financial_transaction_require_finance",
        "loan_application_single_open",
        "loan_approval_require_collateral",
    ):
        connection.execute(text(f"DROP FUNCTION IF EXISTS {function_name}()"))


def seed_reference_data(connection: Connection) -> None:
    """Insert the platform roles and the default collateral type catalogue."""
    for role_name, description in ROLE_SEED:
        connection.execute(
            text(
                "INSERT INTO role (role_name, description) VALUES (:name, :description) "
                "ON CONFLICT (role_name) DO NOTHING"
            ),
            {"name": role_name, "description": description},
        )
    for type_name, description in COLLATERAL_TYPE_SEED:
        connection.execute(
            text(
                "INSERT INTO collateral_type (type_name, description) "
                "VALUES (:name, :description) ON CONFLICT (type_name) DO NOTHING"
            ),
            {"name": type_name, "description": description},
        )
