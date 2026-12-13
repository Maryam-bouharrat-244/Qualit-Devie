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


def test_environment_tables_and_spatial_index_exist() -> None:
    tables = run_async(
        fetch_all(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_name LIKE 'environmental_%'
            """
        )
    )
    indexes = run_async(
        fetch_all(
            """
            SELECT indexname FROM pg_indexes
            WHERE schemaname = 'public' AND tablename = 'environmental_observations'
            """
        )
    )

    assert {row[0] for row in tables} == {
        "environmental_sources",
        "environmental_observations",
        "environmental_import_runs",
    }
    assert ("environmental_observations_geometry_gist_idx",) in indexes


def test_coordinate_transform_and_synthetic_spatial_operations() -> None:
    rows = run_async(
        fetch_all(
            """
            WITH sample AS (
                SELECT ST_Transform(ST_SetSRID(ST_MakePoint(2.3522, 48.8566), 4326), 2154) AS point
            ), zones AS (
                SELECT point, ST_Buffer(point, 100) AS zone, ST_Translate(point, 1000, 0) AS site
                FROM sample
            )
            SELECT
                ST_SRID(point),
                ST_Contains(zone, point),
                ST_Intersects(zone, point),
                ST_Within(point, zone),
                ST_DWithin(point, site, 1000.01),
                ROUND(ST_Distance(point, site))::INTEGER
            FROM zones
            """
        )
    )

    assert rows == [(2154, True, True, True, True, 1000)]