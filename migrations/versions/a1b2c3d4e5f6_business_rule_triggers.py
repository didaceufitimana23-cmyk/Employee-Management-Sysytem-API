"""business rule triggers and reference data

Revision ID: a1b2c3d4e5f6
Revises: 0451795886e2
Create Date: 2026-12-02 09:30:00.000000

"""
from typing import Sequence, Union

from alembic import op

from app.db.bootstrap import drop_triggers, install_triggers, seed_reference_data

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "0451795886e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Install the DB-enforced business rules and seed reference data."""
    connection = op.get_bind()
    install_triggers(connection)
    seed_reference_data(connection)


def downgrade() -> None:
    """Remove the business-rule triggers (reference data is kept)."""
    drop_triggers(op.get_bind())
