import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar

from sqlalchemy import text

from app.db.session import create_database_engine

ResultType = TypeVar("ResultType")

PROPERTY_MARKET_TABLES = {
    "property_market_import_runs",
    "property_transactions",
    "property_market_statistics",
}
PROPERTY_MARKET_INDEXES = {
    "property_market_import_runs_dataset_year_idx",
    "property_transactions_geometry_gist_idx",
    "property_transactions_iris_lookup_idx",
    "property_transactions_commune_lookup_idx",
    "property_market_statistics_iris_unique_idx",
    "property_market_statistics_commune_unique_idx",
    "property_market_statistics_iris_lookup_idx",
    "property_market_statistics_commune_lookup_idx",
}


def run_async(coroutine: Coroutine[Any, Any, ResultType]) -> ResultType:
    return asyncio.run(coroutine)


async def fetch_all(statement: str) -> list[tuple[Any, ...]]:
    engine = create_database_engine()
    try:
        async with engine.connect() as connection:
            result = await connection.execute(text(statement))
            return [tuple(row) for row in result]
    finally:
        await engine.dispose()


def test_property_market_tables_exist() -> None:
    rows = run_async(
        fetch_all(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name LIKE 'property_%'
            """
        )
    )

    assert {row[0] for row in rows} == PROPERTY_MARKET_TABLES


def test_property_market_indexes_exist() -> None:
    rows = run_async(
        fetch_all(
            """
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND indexname LIKE 'property_%'
            """
        )
    )

    assert PROPERTY_MARKET_INDEXES.issubset({row[0] for row in rows})


def test_property_transactions_use_lambert_93_points() -> None:
    rows = run_async(
        fetch_all(
            """
            SELECT type, srid
            FROM geometry_columns
            WHERE f_table_schema = 'public'
              AND f_table_name = 'property_transactions'
              AND f_geometry_column = 'geometry'
            """
        )
    )

    assert rows == [("POINT", 2154)]


def test_statistics_enforce_one_geography_and_idempotence() -> None:
    rows = run_async(
        fetch_all(
            """
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND tablename = 'property_market_statistics'
              AND indexname IN (
                  'property_market_statistics_iris_unique_idx',
                  'property_market_statistics_commune_unique_idx'
              )
            """
        )
    )
    checks = run_async(
        fetch_all(
            """
            SELECT constraint_name
            FROM information_schema.table_constraints
            WHERE table_schema = 'public'
              AND table_name = 'property_market_statistics'
              AND constraint_type = 'CHECK'
            """
        )
    )

    assert {row[0] for row in rows} == {
        "property_market_statistics_iris_unique_idx",
        "property_market_statistics_commune_unique_idx",
    }
    assert ("property_market_statistics_single_geography_check",) in checks


def test_statistics_enforce_publication_threshold() -> None:
    rows = run_async(
        fetch_all(
            """
                        SELECT pg_get_constraintdef(constraint_definition.oid)
                        FROM pg_constraint AS constraint_definition
                        JOIN pg_class AS target_table
                            ON target_table.oid = constraint_definition.conrelid
                        JOIN pg_namespace AS target_schema
                            ON target_schema.oid = target_table.relnamespace
                        WHERE target_schema.nspname = 'public'
                            AND target_table.relname = 'property_market_statistics'
                            AND constraint_definition.contype = 'c'
            """
        )
    )

    assert any("transaction_count >= 5" in row[0] for row in rows)


def test_transactions_do_not_store_personal_identity_fields() -> None:
    rows = run_async(
        fetch_all(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'property_transactions'
            """
        )
    )
    forbidden_columns = {
        "seller_name",
        "buyer_name",
        "seller_id",
        "buyer_id",
        "owner_name",
    }

    assert forbidden_columns.isdisjoint({row[0] for row in rows})