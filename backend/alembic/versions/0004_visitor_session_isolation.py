"""Add nullable indexed visitor_session_id columns for anonymous visitor isolation.

Revision ID: 0004_visitor_session_isolation
Revises: 0003_widen_verification_columns
Create Date: 2026-12-10 19:15:00.000000

Non-destructive additive migration preserving all existing SQLite and PostgreSQL rows.
Legacy rows retain visitor_session_id = NULL and are never exposed to new anonymous
visitor sessions.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0004_visitor_session_isolation"
down_revision = "0003_widen_verification_columns"
branch_labels = None
depends_on = None

VISITOR_SCOPED_TABLES = (
    "paper_portfolios",
    "research_reports",
    "daily_briefings",
    "research_history",
    "research_sessions",
    "evidence_claims",
    "verification_sessions",
    "firewall_decisions",
    "document_integrity_records",
    "market_shock_events",
    "forecasts",
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    for table_name in VISITOR_SCOPED_TABLES:
        if table_name not in tables:
            continue
        existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
        existing_idxs = {ix["name"] for ix in inspector.get_indexes(table_name)}
        idx_name = f"ix_{table_name}_visitor_session_id"

        if "visitor_session_id" not in existing_cols:
            with op.batch_alter_table(table_name, schema=None) as batch_op:
                batch_op.add_column(sa.Column("visitor_session_id", sa.String(length=64), nullable=True))
                batch_op.create_index(idx_name, ["visitor_session_id"], unique=False)
        elif idx_name not in existing_idxs:
            op.create_index(idx_name, table_name, ["visitor_session_id"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    for table_name in reversed(VISITOR_SCOPED_TABLES):
        if table_name not in tables:
            continue
        existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
        existing_idxs = {ix["name"] for ix in inspector.get_indexes(table_name)}
        idx_name = f"ix_{table_name}_visitor_session_id"

        if "visitor_session_id" in existing_cols:
            with op.batch_alter_table(table_name, schema=None) as batch_op:
                if idx_name in existing_idxs:
                    batch_op.drop_index(idx_name)
                batch_op.drop_column("visitor_session_id")
