"""Connected phones and sensors, their sync history, and where each reading came from.

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def _owned() -> list[sa.Column]:
    """The columns every patient-owned table has."""
    now = sa.text("now()")
    when = sa.DateTime(timezone=True)
    return [
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", when, server_default=now, nullable=False),
        sa.Column("updated_at", when, server_default=now, nullable=False),
    ]


def upgrade() -> None:
    when = sa.DateTime(timezone=True)
    json = postgresql.JSONB(astext_type=sa.Text())
    op.create_table(
        "device_connections",
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("label", sa.String(length=60), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=True),
        sa.Column("code_expires_at", when, nullable=True),
        sa.Column("token_hash", sa.String(length=64), nullable=True),
        sa.Column("permissions", json, server_default="[]", nullable=False),
        sa.Column("background", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("connected_at", when, nullable=True),
        sa.Column("disconnected_at", when, nullable=True),
        sa.Column("last_sync_at", when, nullable=True),
        sa.Column("last_error", sa.String(length=30), nullable=True),
        *_owned(),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient_profiles.id"],
            name=op.f("fk_device_connections_patient_id_patient_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_device_connections")),
        sa.UniqueConstraint("code_hash", name=op.f("uq_device_connections_code_hash")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_device_connections_token_hash")),
    )
    op.create_index(op.f("ix_device_connections_patient_id"), "device_connections", ["patient_id"])
    zero = {"server_default": "0", "nullable": False}
    op.create_table(
        "sync_runs",
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("trigger", sa.String(length=12), nullable=False),
        sa.Column("error", sa.String(length=30), nullable=True),
        sa.Column("received", sa.Integer(), **zero),
        sa.Column("added", sa.Integer(), **zero),
        sa.Column("updated", sa.Integer(), **zero),
        sa.Column("duplicates", sa.Integer(), **zero),
        sa.Column("removed", sa.Integer(), **zero),
        sa.Column("rejected", json, server_default="{}", nullable=False),
        sa.Column("origins", json, server_default="[]", nullable=False),
        sa.Column("first_at", when, nullable=True),
        sa.Column("last_at", when, nullable=True),
        *_owned(),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["device_connections.id"],
            name=op.f("fk_sync_runs_connection_id_device_connections"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patient_profiles.id"],
            name=op.f("fk_sync_runs_patient_id_patient_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sync_runs")),
    )
    op.create_index(op.f("ix_sync_runs_connection_id"), "sync_runs", ["connection_id"])
    op.create_index(op.f("ix_sync_runs_patient_id"), "sync_runs", ["patient_id"])
    # Empty for every reading stored so far: uploaded exports and entries by hand.
    op.add_column("measurements", sa.Column("connection_id", sa.Uuid(), nullable=True))
    op.add_column("measurements", sa.Column("origin", sa.String(length=100), nullable=True))
    op.add_column("measurements", sa.Column("external_id", sa.String(length=80), nullable=True))
    op.add_column("measurements", sa.Column("received_at", when, nullable=True))
    op.create_foreign_key(
        op.f("fk_measurements_connection_id_device_connections"),
        "measurements",
        "device_connections",
        ["connection_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_measurements_connection_record", "measurements", ["connection_id", "external_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_measurements_connection_record", table_name="measurements")
    op.drop_constraint(
        op.f("fk_measurements_connection_id_device_connections"), "measurements", type_="foreignkey"
    )
    for name in ("received_at", "external_id", "origin", "connection_id"):
        op.drop_column("measurements", name)
    op.drop_table("sync_runs")
    op.drop_table("device_connections")
