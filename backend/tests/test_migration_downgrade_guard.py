"""Regression checks for non-destructive verification-column migration downgrades."""

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text


MIGRATION_FILE = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "0003_widen_verification_columns.py"
)
SPEC = importlib.util.spec_from_file_location("stockwise_widen_verification_columns", MIGRATION_FILE)
MIGRATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)


def test_migration_downgrade_guard_accepts_values_that_fit_sqlite_column():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE verification_sessions (matching_method VARCHAR(255))"))
        connection.execute(text("INSERT INTO verification_sessions VALUES (:value)"), {"value": "x" * 120})

        MIGRATION._assert_downgrade_safe(connection, inspect(connection), "verification_sessions", "matching_method", 120)


def test_migration_downgrade_guard_refuses_data_loss_before_column_narrowing():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE verification_sessions (matching_method VARCHAR(255))"))
        connection.execute(text("INSERT INTO verification_sessions VALUES (:value)"), {"value": "x" * 121})

        with pytest.raises(RuntimeError, match="existing data contains a 121-character value"):
            MIGRATION._assert_downgrade_safe(
                connection,
                inspect(connection),
                "verification_sessions",
                "matching_method",
                120,
            )
