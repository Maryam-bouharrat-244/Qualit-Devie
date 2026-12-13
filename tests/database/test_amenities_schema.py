import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar

from sqlalchemy import text

from app.db.session import create_database_engine

ResultType = TypeVar("ResultType")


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


def test_amenity_tables_and_indexes_exist() -> None:
    tables = run_async(
        fetch_all(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name IN ('amenities', 'location_amenity_distances', 'amenity_import_runs')
            """
        )
    )
    indexes = run_async(
        fetch_all(
            """
            SELECT indexname FROM pg_indexes
            WHERE schemaname = 'public' AND tablename = 'amenities'
            """
        )
    )

    assert {row[0] for row in tables} == {
        "amenities",
        "location_amenity_distances",
        "amenity_import_runs",
    }
    index_names = {row[0] for row in indexes}
    assert "amenities_geometry_gist_idx" in index_names
    assert "amenities_category_idx" in index_names


def test_metric_distance_and_radius_search_are_correct() -> None:
    rows = run_async(
        fetch_all(
            """
            WITH point AS (
                SELECT ST_Transform(ST_SetSRID(ST_MakePoint(2.3522, 48.8566), 4326), 2154) AS geometry
            ), candidate AS (
                SELECT ST_Translate(point.geometry, 400, 0) AS geometry FROM point
            )
            SELECT
                ROUND(ST_Distance(point.geometry, candidate.geometry))::INTEGER,
                ST_DWithin(point.geometry, candidate.geometry, 500),
                ST_DWithin(point.geometry, candidate.geometry, 300)
            FROM point, candidate
            """
        )
    )

    assert rows == [(400, True, False)]
