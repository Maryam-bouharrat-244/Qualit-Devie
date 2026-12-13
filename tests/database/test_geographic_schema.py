import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.db.session import create_database_engine

ResultType = TypeVar("ResultType")

GEOGRAPHIC_TABLES = {"regions", "departments", "communes", "iris", "locations"}
INDICATOR_TABLES = {"indicator_definitions", "indicator_values", "indicator_import_runs"}
GEOMETRY_COLUMNS = {
    "regions": ("MULTIPOLYGON", 2154),
    "departments": ("MULTIPOLYGON", 2154),
    "communes": ("MULTIPOLYGON", 2154),
    "iris": ("MULTIPOLYGON", 2154),
    "locations": ("POINT", 2154),
}
FOREIGN_KEYS = {
    ("departments", "region_id", "regions", "id"),
    ("communes", "department_id", "departments", "id"),
    ("iris", "commune_id", "communes", "id"),
    ("locations", "commune_id", "communes", "id"),
    ("locations", "iris_id", "iris", "id"),
}
SPATIAL_INDEXES = {
    "regions_geometry_gist_idx",
    "departments_geometry_gist_idx",
    "communes_geometry_gist_idx",
    "iris_geometry_gist_idx",
    "locations_geometry_gist_idx",
}
NON_SPATIAL_INDEXES = {
    "departments_region_id_idx",
    "communes_department_id_idx",
    "communes_name_gin_idx",
    "iris_code_iris_key",
    "iris_commune_id_idx",
    "locations_postcode_idx",
    "locations_commune_id_idx",
    "locations_iris_id_idx",
    "locations_address_gin_idx",
    "locations_ban_id_idx",
    "regions_reference_year_idx",
    "departments_reference_year_idx",
    "communes_reference_year_idx",
    "iris_reference_year_idx",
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


def test_geographic_tables_exist() -> None:
    rows = run_async(
        fetch_all(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name IN ('regions', 'departments', 'communes', 'iris', 'locations')
            """
        )
    )

    assert {row[0] for row in rows} == GEOGRAPHIC_TABLES


def test_indicator_tables_and_unique_indexes_exist() -> None:
    tables = run_async(
        fetch_all(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name IN (
                  'indicator_definitions', 'indicator_values', 'indicator_import_runs'
              )
            """
        )
    )
    indexes = run_async(
        fetch_all(
            """
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND indexname IN (
                  'indicator_values_iris_unique_idx',
                  'indicator_values_commune_unique_idx',
                  'indicator_values_location_unique_idx'
              )
            """
        )
    )

    assert {row[0] for row in tables} == INDICATOR_TABLES
    assert {row[0] for row in indexes} == {
        "indicator_values_iris_unique_idx",
        "indicator_values_commune_unique_idx",
        "indicator_values_location_unique_idx",
    }


def test_postgis_is_active() -> None:
    rows = run_async(fetch_all("SELECT extname FROM pg_extension WHERE extname = 'postgis'"))

    assert rows == [("postgis",)]


def test_geometry_types_and_srid() -> None:
    rows = run_async(
        fetch_all(
            """
            SELECT f_table_name, type, srid
            FROM geometry_columns
            WHERE f_table_schema = 'public'
              AND f_table_name IN ('regions', 'departments', 'communes', 'iris', 'locations')
            """
        )
    )

    assert {row[0]: (row[1], row[2]) for row in rows} == GEOMETRY_COLUMNS


def test_geographic_tables_keep_reference_year() -> None:
    rows = run_async(
        fetch_all(
            """
            SELECT table_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND column_name = 'reference_year'
              AND table_name IN ('regions', 'departments', 'communes', 'iris')
            """
        )
    )

    assert {row[0] for row in rows} == {"regions", "departments", "communes", "iris"}


def test_foreign_key_relations_exist() -> None:
    rows = run_async(
        fetch_all(
            """
            SELECT
                constraints.table_name,
                key_columns.column_name,
                referenced_columns.table_name,
                referenced_columns.column_name
            FROM information_schema.table_constraints AS constraints
            JOIN information_schema.key_column_usage AS key_columns
              ON constraints.constraint_name = key_columns.constraint_name
             AND constraints.constraint_schema = key_columns.constraint_schema
            JOIN information_schema.constraint_column_usage AS referenced_columns
              ON constraints.constraint_name = referenced_columns.constraint_name
             AND constraints.constraint_schema = referenced_columns.constraint_schema
            WHERE constraints.constraint_type = 'FOREIGN KEY'
              AND constraints.constraint_schema = 'public'
            """
        )
    )

    assert FOREIGN_KEYS.issubset(set(rows))


def test_spatial_indexes_exist() -> None:
    rows = run_async(
        fetch_all(
            """
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND indexdef ILIKE '% USING gist %'
            """
        )
    )

    assert SPATIAL_INDEXES.issubset({row[0] for row in rows})


def test_relational_and_text_indexes_exist() -> None:
    rows = run_async(
        fetch_all(
            """
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public'
            """
        )
    )

    assert NON_SPATIAL_INDEXES.issubset({row[0] for row in rows})


async def insert_test_location(connection: AsyncConnection) -> tuple[str, int, bool]:
    region_id = (
        await connection.execute(
            text("INSERT INTO regions (code, name) VALUES ('TST-RUN', 'TEST Runtime Region') RETURNING id")
        )
    ).scalar_one()
    department_id = (
        await connection.execute(
            text(
                """
                INSERT INTO departments (region_id, code, name)
                VALUES (:region_id, 'TST-DPT', 'TEST Runtime Department')
                RETURNING id
                """
            ),
            {"region_id": region_id},
        )
    ).scalar_one()
    commune_id = (
        await connection.execute(
            text(
                """
                INSERT INTO communes (department_id, insee_code, name)
                VALUES (:department_id, 'TST-COM', 'TEST Runtime Commune')
                RETURNING id
                """
            ),
            {"department_id": department_id},
        )
    ).scalar_one()
    iris_id = (
        await connection.execute(
            text(
                """
                INSERT INTO iris (commune_id, code_iris, name)
                VALUES (:commune_id, 'TST-IRIS', 'TEST Runtime IRIS')
                RETURNING id
                """
            ),
            {"commune_id": commune_id},
        )
    ).scalar_one()
    location_id = (
        await connection.execute(
            text(
                """
                INSERT INTO locations (
                    address, latitude, longitude, geometry, commune_id, iris_id, source
                )
                VALUES (
                    'TEST Runtime Address',
                    46.5,
                    2.5,
                    ST_SetSRID(ST_MakePoint(700000, 6600000), 2154),
                    :commune_id,
                    :iris_id,
                    'TEST'
                )
                RETURNING id
                """
            ),
            {"commune_id": commune_id, "iris_id": iris_id},
        )
    ).scalar_one()
    result = (
        await connection.execute(
            text(
                """
                SELECT
                    GeometryType(geometry),
                    ST_SRID(geometry),
                    ST_DWithin(
                        geometry,
                        ST_SetSRID(ST_MakePoint(700010, 6600010), 2154),
                        20
                    )
                FROM locations
                WHERE id = :location_id
                """
            ),
            {"location_id": location_id},
        )
    ).one()

    return result[0], result[1], result[2]


async def verify_location_in_transaction() -> tuple[str, int, bool]:
    engine = create_database_engine()
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                return await insert_test_location(connection)
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()


def test_point_insertion_and_st_dwithin() -> None:
    geometry_type, srid, is_within = run_async(verify_location_in_transaction())

    assert geometry_type == "POINT"
    assert srid == 2154
    assert is_within is True