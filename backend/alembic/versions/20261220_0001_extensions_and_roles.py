"""Extensions and roles.

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# vector: RAG; citext: case-insensitive email; btree_gist: no double booking; pg_trgm: search
EXTENSIONS = ("vector", "citext", "btree_gist", "pg_trgm")


def upgrade() -> None:
    for name in EXTENSIONS:
        op.execute(f"CREATE EXTENSION IF NOT EXISTS {name}")
    roles = op.create_table(
        "roles",
        sa.Column("id", sa.Uuid(), server_default=sa.func.gen_random_uuid(), nullable=False),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("description", sa.String(200), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_roles"),
        sa.UniqueConstraint("code", name="uq_roles_code"),
    )
    op.bulk_insert(
        roles,
        [
            {"code": "patient", "description": "Owns and shares their own health data"},
            {"code": "doctor", "description": "Reads data that patients consent to share"},
            {"code": "hospital_admin", "description": "Manages one hospital; no clinical data"},
            {"code": "platform_admin", "description": "Approves hospitals and verifies doctors"},
        ],
    )


def downgrade() -> None:
    op.drop_table("roles")
    for name in reversed(EXTENSIONS):
        op.execute(f"DROP EXTENSION IF EXISTS {name}")
