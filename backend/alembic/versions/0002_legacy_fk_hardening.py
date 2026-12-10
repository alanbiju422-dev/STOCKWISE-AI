"""Retroactively harden missing foreign keys on pre-existing Phase 1/2 databases (DEF-07).

Revision ID: 0002_legacy_fk_hardening
Revises: 0001_stockwise_complete
Create Date: 2026-12-10 12:30:00.000000

Works cleanly on BOTH SQLite and PostgreSQL:
- Fresh databases created by revision 0001 already have these FKs (no-op verified via inspector).
- Pre-existing pre-Alembic databases get orphaned parent references cleanly nulled before attaching
  named foreign-key constraints via batch_alter_table so upgrades never fail or lose report/doc rows.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect, text

revision = "0002_legacy_fk_hardening"
down_revision = "0001_stockwise_complete"
branch_labels = None
depends_on = None


def _has_fk_on_column(inspector, table_name: str, column_name: str) -> bool:
    for fk in inspector.get_foreign_keys(table_name):
        if list(fk.get("constrained_columns") or []) == [column_name]:
            return True
    return False


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    # 1. Harden research_reports foreign keys on pre-existing databases
    if "research_reports" in tables:
        need_debate_fk = (
            "research_sessions" in tables
            and not _has_fk_on_column(inspector, "research_reports", "debate_session_id")
        )
        need_forecast_fk = (
            "forecasts" in tables
            and not _has_fk_on_column(inspector, "research_reports", "forecast_id")
        )
        if need_debate_fk:
            bind.execute(
                text(
                    "UPDATE research_reports SET debate_session_id = NULL "
                    "WHERE debate_session_id IS NOT NULL "
                    "AND debate_session_id NOT IN (SELECT id FROM research_sessions)"
                )
            )
        if need_forecast_fk:
            bind.execute(
                text(
                    "UPDATE research_reports SET forecast_id = NULL "
                    "WHERE forecast_id IS NOT NULL "
                    "AND forecast_id NOT IN (SELECT id FROM forecasts)"
                )
            )
        if need_debate_fk or need_forecast_fk:
            with op.batch_alter_table("research_reports") as batch_op:
                if need_debate_fk:
                    batch_op.create_foreign_key(
                        "fk_research_reports_debate_session_id",
                        "research_sessions",
                        ["debate_session_id"],
                        ["id"],
                        ondelete="SET NULL",
                    )
                if need_forecast_fk:
                    batch_op.create_foreign_key(
                        "fk_research_reports_forecast_id",
                        "forecasts",
                        ["forecast_id"],
                        ["id"],
                        ondelete="SET NULL",
                    )

    # 2. Harden document_integrity_records foreign key on pre-existing databases
    if "document_integrity_records" in tables and "firewall_decisions" in tables:
        if not _has_fk_on_column(inspector, "document_integrity_records", "firewall_decision_id"):
            bind.execute(
                text(
                    "UPDATE document_integrity_records SET firewall_decision_id = NULL "
                    "WHERE firewall_decision_id IS NOT NULL "
                    "AND firewall_decision_id NOT IN (SELECT id FROM firewall_decisions)"
                )
            )
            with op.batch_alter_table("document_integrity_records") as batch_op:
                batch_op.create_foreign_key(
                    "fk_document_integrity_firewall_decision_id",
                    "firewall_decisions",
                    ["firewall_decision_id"],
                    ["id"],
                    ondelete="SET NULL",
                )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    if "document_integrity_records" in tables:
        fk_names = {fk.get("name") for fk in inspector.get_foreign_keys("document_integrity_records")}
        if "fk_document_integrity_firewall_decision_id" in fk_names:
            with op.batch_alter_table("document_integrity_records") as batch_op:
                batch_op.drop_constraint("fk_document_integrity_firewall_decision_id", type_="foreignkey")

    if "research_reports" in tables:
        fk_names = {fk.get("name") for fk in inspector.get_foreign_keys("research_reports")}
        drop_debate = "fk_research_reports_debate_session_id" in fk_names
        drop_forecast = "fk_research_reports_forecast_id" in fk_names
        if drop_debate or drop_forecast:
            with op.batch_alter_table("research_reports") as batch_op:
                if drop_debate:
                    batch_op.drop_constraint("fk_research_reports_debate_session_id", type_="foreignkey")
                if drop_forecast:
                    batch_op.drop_constraint("fk_research_reports_forecast_id", type_="foreignkey")
