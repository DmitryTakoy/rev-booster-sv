"""Initial tables

Revision ID: 001
Revises:
Create Date: 2026-02-27
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False, unique=True, index=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "smartvend_auth",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, unique=True),
        sa.Column("organization_key", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "controllers",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("serial_number", sa.String(), nullable=True),
        sa.Column("human_name", sa.String(), nullable=True),
        sa.Column("timezone", sa.String(), nullable=True, server_default="Europe/Moscow"),
    )

    op.create_table(
        "user_controllers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "controller_id", sa.String(), sa.ForeignKey("controllers.id"), nullable=False
        ),
        sa.Column("is_active", sa.Boolean(), default=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "user_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, unique=True),
        sa.Column("changes_per_day", sa.Integer(), server_default="1"),
        sa.Column("preferred_times", sa.JSON(), nullable=True),
        sa.Column("max_up_pct", sa.Float(), server_default="10.0"),
        sa.Column("max_down_pct", sa.Float(), server_default="10.0"),
    )

    op.create_table(
        "sales",
        sa.Column("sale_id", sa.String(), primary_key=True),
        sa.Column(
            "controller_id",
            sa.String(),
            sa.ForeignKey("controllers.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("created_at", sa.Integer(), nullable=False, index=True),
        sa.Column("total_price", sa.Integer(), server_default="0"),
        sa.Column("income", sa.Integer(), server_default="0"),
        sa.Column("inserted_money", sa.Integer(), server_default="0"),
        sa.Column("bill", sa.Integer(), server_default="0"),
        sa.Column("coin", sa.Integer(), server_default="0"),
        sa.Column("digital", sa.Integer(), server_default="0"),
        sa.Column("remote_payment", sa.Integer(), server_default="0"),
        sa.Column("remote_deposit", sa.Integer(), server_default="0"),
        sa.Column("quantity", sa.Integer(), server_default="0"),
        sa.Column("payment_types", sa.JSON(), nullable=True),
        sa.Column("raw", sa.JSON(), nullable=True),
    )

    op.create_table(
        "report_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "controller_id", sa.String(), sa.ForeignKey("controllers.id"), nullable=False
        ),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("period_from", sa.Integer(), nullable=True),
        sa.Column("period_to", sa.Integer(), nullable=True),
        sa.Column("metrics", sa.JSON(), nullable=True),
        sa.Column("openai_text", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.Integer(), nullable=True),
        sa.Column("recommendation", sa.JSON(), nullable=True),
        sa.Column("feedback", sa.String(), nullable=True),
        sa.Column("feedback_text", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("report_logs")
    op.drop_table("sales")
    op.drop_table("user_settings")
    op.drop_table("user_controllers")
    op.drop_table("controllers")
    op.drop_table("smartvend_auth")
    op.drop_table("users")
