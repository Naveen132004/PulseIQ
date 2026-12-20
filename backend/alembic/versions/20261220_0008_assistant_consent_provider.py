"""Which AI service the patient's assistant consent was given for.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("assistant_consents", sa.Column("provider", sa.String(20), nullable=True))
    # Consent given before this column existed was for the only provider there was.
    op.execute("UPDATE assistant_consents SET provider = 'anthropic'")


def downgrade() -> None:
    op.drop_column("assistant_consents", "provider")
