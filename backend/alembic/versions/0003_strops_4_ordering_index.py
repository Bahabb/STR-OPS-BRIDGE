"""Story 1.3 partial expression index for monotonic ordering guard.

Revision ID: 0003_story_1_3_ordering_index
Revises: 0002_story_1_1_schema
Create Date: 2026-12-16
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003_story_1_3_ordering_index"
down_revision: str | None = "0002_story_1_1_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE INDEX ix_webhook_events_tenant_reservation_processed
        ON webhook_events (tenant_id, (payload_json->>'reservation_external_ref'))
        WHERE status = 'processed'
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_webhook_events_tenant_reservation_processed")
