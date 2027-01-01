"""Macronutrients, daily goals, and claims on places from the public map.

Revision ID: 0015
Revises: 0014
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

GOALS = (
    "calories", "protein_g", "carbs_g", "fat_g", "water_ml", "activity_minutes", "sleep_minutes",
)  # fmt: skip


def upgrade() -> None:
    for name in ("protein_g", "carbs_g", "fat_g"):
        op.add_column("lifestyle_logs", sa.Column(name, sa.Float(), nullable=True))
    op.create_table(
        "wellness_settings",
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        *(sa.Column(name, sa.Integer(), nullable=True) for name in GOALS),
        sa.Column("diet", sa.String(length=20), nullable=True),
        sa.Column("limited_by_doctor", postgresql.JSONB(), nullable=False),
        sa.Column("suggestions", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient_profiles.id"],
            name="fk_wellness_settings_patient_id_patient_profiles",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("patient_id", name="pk_wellness_settings"),
    )
    now = sa.text("now()")
    op.create_table(
        "listing_claims",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("place_ref", sa.String(length=40), nullable=False),
        sa.Column("place_name", sa.String(length=150), nullable=False),
        sa.Column("place_address", sa.String(length=300), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("proof", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_listing_claims_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_listing_claims"),
    )
    for name, column, where in (
        ("uq_listing_claims_open", "user_id", "status IN ('pending', 'approved')"),
        ("uq_listing_claims_approved", "place_ref", "status = 'approved'"),
    ):
        op.create_index(
            name, "listing_claims", [column], unique=True, postgresql_where=sa.text(where)
        )


def downgrade() -> None:
    op.drop_table("listing_claims")
    op.drop_table("wellness_settings")
    for name in ("fat_g", "carbs_g", "protein_g"):
        op.drop_column("lifestyle_logs", name)
