"""Attendance marks and meeting reports."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("applications", sa.Column("present", sa.Boolean(), nullable=True))
    op.create_table(
        "reports",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("reporter_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("meeting_id", sa.BigInteger(), sa.ForeignKey("meetings.id"), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="open"),
        sa.Column("resolution", sa.Text()),
        sa.Column("resolved_by", sa.BigInteger(), sa.ForeignKey("users.id")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('open', 'resolved', 'dismissed')", name="status"),
        sa.UniqueConstraint("meeting_id", "reporter_id", name="uq_reports_meeting_reporter"),
    )
    op.create_index("ix_reports_status_id", "reports", ["status", "id"])


def downgrade() -> None:
    op.drop_table("reports")
    op.drop_column("applications", "present")
