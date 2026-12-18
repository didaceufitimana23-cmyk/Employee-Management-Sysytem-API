"""Add employee management tables

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-18

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.db.bootstrap import install_triggers, seed_reference_data

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "attendance",
        sa.Column("attendance_id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("attendance_date", sa.Date(), nullable=False),
        sa.Column("check_in_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("check_out_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "PRESENT",
                "ABSENT",
                "LATE",
                "HALF_DAY",
                "ON_LEAVE",
                name="attendancestatus",
                native_enum=False,
            ),
            server_default="PRESENT",
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["employee_id"], ["employee.employee_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("attendance_id"),
        sa.UniqueConstraint("employee_id", "attendance_date", name="uq_attendance_employee_day"),
    )
    op.create_index("ix_attendance_employee_id", "attendance", ["employee_id"])

    op.create_table(
        "leave_request",
        sa.Column("leave_id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "leave_type",
            sa.Enum(
                "ANNUAL",
                "SICK",
                "MATERNITY",
                "PATERNITY",
                "UNPAID",
                "OTHER",
                name="leavetype",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "APPROVED",
                "REJECTED",
                "CANCELLED",
                name="leavestatus",
                native_enum=False,
            ),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("reviewed_by", sa.BigInteger(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("end_date >= start_date", name="leave_date_range"),
        sa.ForeignKeyConstraint(["employee_id"], ["employee.employee_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["user_account.user_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("leave_id"),
    )
    op.create_index("ix_leave_request_employee_id", "leave_request", ["employee_id"])
    op.create_index("ix_leave_request_reviewed_by", "leave_request", ["reviewed_by"])

    op.create_table(
        "payroll",
        sa.Column("payroll_id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("employee_id", sa.BigInteger(), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("basic_salary", sa.Numeric(15, 2), nullable=False),
        sa.Column("allowances", sa.Numeric(15, 2), server_default="0.00", nullable=False),
        sa.Column("deductions", sa.Numeric(15, 2), server_default="0.00", nullable=False),
        sa.Column("net_salary", sa.Numeric(15, 2), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "DRAFT",
                "PROCESSED",
                "PAID",
                name="payrollstatus",
                native_enum=False,
            ),
            server_default="DRAFT",
            nullable=False,
        ),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("period_end >= period_start", name="payroll_period_range"),
        sa.ForeignKeyConstraint(["employee_id"], ["employee.employee_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("payroll_id"),
        sa.UniqueConstraint(
            "employee_id",
            "period_start",
            "period_end",
            name="uq_payroll_employee_period",
        ),
    )
    op.create_index("ix_payroll_employee_id", "payroll", ["employee_id"])

    connection = op.get_bind()
    install_triggers(connection)
    seed_reference_data(connection)


def downgrade() -> None:
    connection = op.get_bind()
    for table in ("attendance", "leave_request", "payroll"):
        connection.execute(
            sa.text(f'DROP TRIGGER IF EXISTS trg_{table}_updated_at ON "{table}"')
        )
    op.drop_index("ix_payroll_employee_id", table_name="payroll")
    op.drop_table("payroll")
    op.drop_index("ix_leave_request_reviewed_by", table_name="leave_request")
    op.drop_index("ix_leave_request_employee_id", table_name="leave_request")
    op.drop_table("leave_request")
    op.drop_index("ix_attendance_employee_id", table_name="attendance")
    op.drop_table("attendance")
