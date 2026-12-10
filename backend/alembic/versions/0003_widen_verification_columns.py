"""Widen PostgreSQL-sensitive verification string columns non-destructively (AUDIT-001).

Revision ID: 0003_widen_verification_columns
Revises: 0002_legacy_fk_hardening
Create Date: 2026-12-10 13:15:00.000000

Fixes PostgreSQL runtime StringDataRightTruncation caused by MATCHING_METHOD_LABEL
(139 characters) exceeding VerificationSession.matching_method VARCHAR(120), and widens
related verification display/title columns consistently across SQLAlchemy and Alembic
without truncating meaningful verification data or losing existing rows.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0003_widen_verification_columns"
down_revision = "0002_legacy_fk_hardening"
branch_labels = None
depends_on = None


def _col_length(inspector, table_name: str, column_name: str):
    for col in inspector.get_columns(table_name):
        if col.get("name") == column_name:
            return getattr(col.get("type"), "length", None)
    return None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    if "verification_sessions" in tables:
        mm_len = _col_length(inspector, "verification_sessions", "matching_method")
        pub_len = _col_length(inspector, "verification_sessions", "publisher")
        title_len = _col_length(inspector, "verification_sessions", "source_title")

        needs_mm = mm_len is not None and mm_len < 255
        needs_pub = pub_len is not None and pub_len < 255
        needs_title = title_len is not None and title_len < 512

        if needs_mm or needs_pub or needs_title:
            with op.batch_alter_table("verification_sessions", schema=None) as batch_op:
                if needs_mm:
                    batch_op.alter_column(
                        "matching_method",
                        existing_type=sa.String(length=mm_len),
                        type_=sa.String(length=255),
                        existing_nullable=False,
                    )
                if needs_pub:
                    batch_op.alter_column(
                        "publisher",
                        existing_type=sa.String(length=pub_len),
                        type_=sa.String(length=255),
                        existing_nullable=True,
                    )
                if needs_title:
                    batch_op.alter_column(
                        "source_title",
                        existing_type=sa.String(length=title_len),
                        type_=sa.String(length=512),
                        existing_nullable=True,
                    )

    if "firewall_decisions" in tables:
        sub_len = _col_length(inspector, "firewall_decisions", "submitted_title")
        if sub_len is not None and sub_len < 512:
            with op.batch_alter_table("firewall_decisions", schema=None) as batch_op:
                batch_op.alter_column(
                    "submitted_title",
                    existing_type=sa.String(length=sub_len),
                    type_=sa.String(length=512),
                    existing_nullable=True,
                )


def _assert_downgrade_safe(bind, inspector, table_name: str, column_name: str, target_length: int) -> None:
    """Refuse a narrowing downgrade that would lose values on SQLite or PostgreSQL."""
    if table_name not in inspector.get_table_names():
        return
    column_names = {column["name"] for column in inspector.get_columns(table_name)}
    if column_name not in column_names:
        return

    table = sa.Table(table_name, sa.MetaData(), autoload_with=bind)
    max_length = bind.execute(sa.select(sa.func.max(sa.func.length(table.c[column_name])))).scalar_one_or_none()
    if max_length is not None and max_length > target_length:
        raise RuntimeError(
            f"Cannot downgrade {table_name}.{column_name} to VARCHAR({target_length}): "
            f"existing data contains a {max_length}-character value. Preserve or migrate those values before downgrade."
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())

    # Preflight every narrowing operation before changing any table so a refused
    # downgrade leaves the schema untouched instead of partially reverting it.
    for table_name, column_name, target_length in (
        ("verification_sessions", "matching_method", 120),
        ("verification_sessions", "publisher", 160),
        ("verification_sessions", "source_title", 255),
        ("firewall_decisions", "submitted_title", 255),
    ):
        _assert_downgrade_safe(bind, inspector, table_name, column_name, target_length)

    if "firewall_decisions" in tables:
        sub_len = _col_length(inspector, "firewall_decisions", "submitted_title")
        if sub_len is not None and sub_len > 255:
            with op.batch_alter_table("firewall_decisions", schema=None) as batch_op:
                batch_op.alter_column(
                    "submitted_title",
                    existing_type=sa.String(length=sub_len),
                    type_=sa.String(length=255),
                    existing_nullable=True,
                )

    if "verification_sessions" in tables:
        mm_len = _col_length(inspector, "verification_sessions", "matching_method")
        pub_len = _col_length(inspector, "verification_sessions", "publisher")
        title_len = _col_length(inspector, "verification_sessions", "source_title")
        if (mm_len and mm_len > 120) or (pub_len and pub_len > 160) or (title_len and title_len > 255):
            with op.batch_alter_table("verification_sessions", schema=None) as batch_op:
                if mm_len and mm_len > 120:
                    batch_op.alter_column(
                        "matching_method",
                        existing_type=sa.String(length=mm_len),
                        type_=sa.String(length=120),
                        existing_nullable=False,
                    )
                if pub_len and pub_len > 160:
                    batch_op.alter_column(
                        "publisher",
                        existing_type=sa.String(length=pub_len),
                        type_=sa.String(length=160),
                        existing_nullable=True,
                    )
                if title_len and title_len > 255:
                    batch_op.alter_column(
                        "source_title",
                        existing_type=sa.String(length=title_len),
                        type_=sa.String(length=255),
                        existing_nullable=True,
                    )
