"""add payment table

Revision ID: 0003_add_payments
Revises: 0002_add_missing_columns
Create Date: 2026-12-14 18:15:00
"""
from alembic import op
import sqlalchemy as sa


revision = "0003_add_payments"
down_revision = "0002_add_missing_columns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "payment",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), autoincrement=True, nullable=False),
        sa.Column("rental_request_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("property_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("payer_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("owner_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False, server_default="KONNECT"),
        sa.Column("konnect_payment_ref", sa.String(length=120), nullable=True),
        sa.Column("pay_url", sa.String(length=500), nullable=True),
        sa.Column("order_id", sa.String(length=80), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False, server_default="TND"),
        sa.Column("rent_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("tenant_fee", sa.Numeric(precision=10, scale=2), nullable=False, server_default="0.00"),
        sa.Column("total_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("commission_rate", sa.Numeric(precision=5, scale=4), nullable=False, server_default="0.0500"),
        sa.Column("platform_commission", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("owner_net_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("status", sa.Enum("PENDING", "PAID", "FAILED", "CANCELLED", name="paymentstatus", native_enum=False, length=20), nullable=False, server_default="PENDING"),
        sa.Column("payment_method", sa.String(length=40), nullable=True),
        sa.Column("ticket_number", sa.String(length=50), nullable=True),
        sa.Column("ticket_code", sa.String(length=32), nullable=True),
        sa.Column("paid_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["user.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["payer_id"], ["user.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["property_id"], ["property.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["rental_request_id"], ["rental_request.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("konnect_payment_ref"),
        sa.UniqueConstraint("order_id"),
        sa.UniqueConstraint("ticket_number"),
    )
    op.create_index(op.f("ix_payment_rental_request_id"), "payment", ["rental_request_id"], unique=False)
    op.create_index(op.f("ix_payment_property_id"), "payment", ["property_id"], unique=False)
    op.create_index(op.f("ix_payment_payer_id"), "payment", ["payer_id"], unique=False)
    op.create_index(op.f("ix_payment_owner_id"), "payment", ["owner_id"], unique=False)
    op.create_index(op.f("ix_payment_status"), "payment", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_payment_status"), table_name="payment")
    op.drop_index(op.f("ix_payment_owner_id"), table_name="payment")
    op.drop_index(op.f("ix_payment_payer_id"), table_name="payment")
    op.drop_index(op.f("ix_payment_property_id"), table_name="payment")
    op.drop_index(op.f("ix_payment_rental_request_id"), table_name="payment")
    op.drop_table("payment")
