"""initial schema

Revision ID: b8b235497ece
Revises:
Create Date: 2026-12-22 01:36:37.903136
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b8b235497ece"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def number(name, **kw):
    return sa.Column(name, sa.Integer(), nullable=False, **kw)


def string(name, nullable=False, **kw):
    return sa.Column(name, sa.String(), nullable=nullable, **kw)


def timestamp(name):
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def ref(column, target):
    return sa.ForeignKeyConstraint([column], [target])


def upgrade() -> None:
    op.create_table("services",
        number("id", autoincrement=False), string("name"),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("name"))
    op.create_table("providers",
        number("id", autoincrement=False), string("name"),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        number("monthly_quota", server_default=sa.text("10")),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("name"))
    op.create_table("provider_services",
        number("provider_id"), number("service_id"),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False),
        ref("provider_id", "providers.id"), ref("service_id", "services.id"),
        sa.PrimaryKeyConstraint("provider_id", "service_id"))
    op.create_table("provider_usage",
        number("provider_id"), sa.Column("month", sa.Date(), nullable=False),
        number("used", server_default=sa.text("0")),
        sa.CheckConstraint("used BETWEEN 0 AND 10", name="ck_usage_quota"),
        ref("provider_id", "providers.id"),
        sa.PrimaryKeyConstraint("provider_id", "month"))
    op.create_table("rotation_state",
        number("service_id"), number("next_position", server_default=sa.text("0")),
        ref("service_id", "services.id"),
        sa.PrimaryKeyConstraint("service_id"))
    op.create_table("leads",
        number("id"), string("name"), string("mobile"), string("city"),
        number("service_id"), string("description"),
        string("status", server_default="pending"),
        string("pending_reason", nullable=True), timestamp("created_at"),
        sa.CheckConstraint("status IN ('pending','assigned')", name="ck_lead_status"),
        ref("service_id", "services.id"), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("mobile", "service_id", name="uq_lead_mobile_service"))
    op.create_table("lead_assignments",
        number("lead_id"), number("provider_id"), timestamp("assigned_at"),
        string("notification_status", server_default="pending"),
        number("notification_attempts", server_default=sa.text("0")),
        string("notification_error", nullable=True),
        ref("lead_id", "leads.id"), ref("provider_id", "providers.id"),
        sa.PrimaryKeyConstraint("lead_id", "provider_id"))
    op.create_table("payments",
        number("id"), number("provider_id"),
        string("status", server_default="pending"), timestamp("created_at"),
        ref("provider_id", "providers.id"), sa.PrimaryKeyConstraint("id"))
    op.create_table("payment_events",
        number("id"), string("event_id"), number("payment_id"), string("event_type"),
        timestamp("received_at"), ref("payment_id", "payments.id"),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("event_id"))


def downgrade() -> None:
    for table in ("payment_events", "payments", "lead_assignments", "leads",
                  "rotation_state", "provider_usage", "provider_services",
                  "providers", "services"):
        op.drop_table(table)