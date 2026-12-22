"""seed data

Revision ID: c7890f6bc013
Revises: b8b235497ece
Create Date: 2026-12-22 01:38:12.900486
"""
from typing import Sequence, Union

from alembic import op

revision: str = "c7890f6bc013"
down_revision: Union[str, Sequence[str], None] = "b8b235497ece"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("INSERT INTO services (id, name) VALUES (1,'Service 1'),(2,'Service 2'),(3,'Service 3')")
    op.execute("INSERT INTO providers (id, name) SELECT g, 'Provider ' || g FROM generate_series(1,8) g")
    op.execute("""
        INSERT INTO provider_services (provider_id, service_id, is_mandatory)
        SELECT p.id, s.id,
               (s.id=1 AND p.id=1) OR (s.id=2 AND p.id=5) OR (s.id=3 AND p.id IN (1,4))
        FROM providers p JOIN services s
          ON (s.id=1 AND p.id<=4) OR (s.id=2 AND p.id>=5) OR s.id=3
    """)
    op.execute("INSERT INTO rotation_state (service_id) VALUES (1),(2),(3)")


def downgrade() -> None:
    # Rows that reference providers and services must go first.
    for table in ("payment_events", "payments", "lead_assignments", "leads",
                  "provider_usage", "rotation_state", "provider_services",
                  "providers", "services"):
        op.execute(f"DELETE FROM {table}")