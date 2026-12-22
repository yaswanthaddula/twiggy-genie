"""add delivery_phone, payment_method, and payment_status to orders

Revision ID: 0006_order_payment_and_phone
Revises: 0005_agent_sessions
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006_order_payment_and_phone"
down_revision: Union[str, None] = "0005_agent_sessions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("orders") as batch_op:
        batch_op.add_column(
            sa.Column("delivery_phone", sa.String(length=30), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "payment_method",
                sa.String(length=30),
                nullable=False,
                server_default="COD_SIMULATED",
            )
        )
        batch_op.add_column(
            sa.Column(
                "payment_status",
                sa.String(length=30),
                nullable=False,
                server_default="SIMULATED",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("orders") as batch_op:
        batch_op.drop_column("payment_status")
        batch_op.drop_column("payment_method")
        batch_op.drop_column("delivery_phone")
