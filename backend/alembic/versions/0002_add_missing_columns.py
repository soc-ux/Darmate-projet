"""add rejection_reason and looking_for columns

Revision ID: 0002_add_missing_columns
Revises: 208991d96e75
Create Date: 2026-12-08 00:05:00
"""
from alembic import op
import sqlalchemy as sa


revision = "0002_add_missing_columns"
down_revision = "208991d96e75"
branch_labels = None
depends_on = None


def _cols(table_name: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table_name)}


def upgrade() -> None:
    if "rejection_reason" not in _cols("property"):
        op.add_column("property", sa.Column("rejection_reason", sa.Text(), nullable=True))
    if "looking_for" not in _cols("roommate_profile"):
        op.add_column(
            "roommate_profile",
            sa.Column("looking_for", sa.String(length=10), nullable=False, server_default="ROOM"),
        )


def downgrade() -> None:
    if "looking_for" in _cols("roommate_profile"):
        op.drop_column("roommate_profile", "looking_for")
    if "rejection_reason" in _cols("property"):
        op.drop_column("property", "rejection_reason")
