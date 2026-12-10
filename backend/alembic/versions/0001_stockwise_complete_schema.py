"""Initial complete non-destructive schema and hardening migration for STOCKWISE AI.

Revision ID: 0001_stockwise_complete
Revises: None
Create Date: 2026-12-10 00:00:00.000000

Works safely on BOTH:
1. A clean brand-new SQLite or PostgreSQL database (creates all 20 ORM tables with FKs, indexes, and unique constraints).
2. An existing pre-Alembic Phase 1/2 database (preserves all existing rows and adds new tables, nullable columns,
   and unique constraints non-destructively).
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

from app.database import Base
from app.models import (  # noqa: F401
    debate,
    evidence,
    firewall,
    forecast,
    intelligence,
    market_cache,
    portfolio,
    research,
    shock,
)

revision = "0001_stockwise_complete"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1. Create any missing tables idempotently from authoritative SQLAlchemy ORM metadata
    Base.metadata.create_all(bind=bind, checkfirst=True)

    # Refresh inspector after create_all
    inspector = inspect(bind)

    # 2. Non-destructive column upgrades for pre-existing Phase 1/2 databases
    if "research_history" in existing_tables:
        rh_cols = {c["name"] for c in inspector.get_columns("research_history")}
        if "risk_level" not in rh_cols:
            with op.batch_alter_table("research_history") as batch_op:
                batch_op.add_column(sa.Column("risk_level", sa.String(length=32), nullable=True))

    if "document_integrity_records" in existing_tables:
        dir_cols = {c["name"] for c in inspector.get_columns("document_integrity_records")}
        if "firewall_decision_id" not in dir_cols:
            with op.batch_alter_table("document_integrity_records") as batch_op:
                batch_op.add_column(sa.Column("firewall_decision_id", sa.Integer(), nullable=True))
                batch_op.create_index("ix_document_integrity_records_firewall_decision_id", ["firewall_decision_id"])

    if "portfolio_holdings" in existing_tables:
        existing_uqs = {uq.get("name") for uq in inspector.get_unique_constraints("portfolio_holdings")}
        if "uq_portfolio_holding_symbol" not in existing_uqs:
            with op.batch_alter_table("portfolio_holdings") as batch_op:
                batch_op.create_unique_constraint(
                    "uq_portfolio_holding_symbol",
                    ["portfolio_id", "stock_symbol"],
                )


def downgrade() -> None:
    # Conservative downgrade: remove only newly added Phase G/D/I tables to protect core user data
    bind = op.get_bind()
    inspector = inspect(bind)
    existing = set(inspector.get_table_names())
    for tbl in ("job_run_logs", "calibration_runs", "market_history_cache"):
        if tbl in existing:
            op.drop_table(tbl)
