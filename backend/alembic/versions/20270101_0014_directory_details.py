"""Fees, cities and positions for the directory, and one visit at a time for each patient.

Revision ID: 0014
Revises: 0013
"""

import sqlalchemy as sa

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("doctor_profiles", sa.Column("consultation_fee", sa.Integer(), nullable=True))
    op.add_column("doctor_profiles", sa.Column("city", sa.String(length=80), nullable=True))
    op.add_column("hospitals", sa.Column("website", sa.String(length=200), nullable=True))
    op.add_column("hospitals", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("hospitals", sa.Column("longitude", sa.Float(), nullable=True))
    # Stops with an error if a patient already holds two open visits at one time. Cancel one of
    # them first; the migration doesn't choose for them.
    op.create_index(
        "uq_appointments_patient_time",
        "appointments",
        ["patient_id", "starts_at"],
        unique=True,
        postgresql_where=sa.text("status IN ('requested', 'accepted')"),
    )


def downgrade() -> None:
    op.drop_index("uq_appointments_patient_time", table_name="appointments")
    for name in ("longitude", "latitude", "website"):
        op.drop_column("hospitals", name)
    op.drop_column("doctor_profiles", "city")
    op.drop_column("doctor_profiles", "consultation_fee")
