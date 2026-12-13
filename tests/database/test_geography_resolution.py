import asyncio

from sqlalchemy import text

from app.db.session import create_database_engine
from app.services.geocoding.schemas import GeocodingCandidate
from app.services.geography.service import GeographyService
from app.services.locations import LocationService

LATITUDE = 48.8555
LONGITUDE = 2.36041


async def insert_synthetic_hierarchy() -> None:
    engine = create_database_engine()
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    """
                    WITH center AS (
                        SELECT ST_Transform(
                            ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326),
                            2154
                        ) AS geometry
                    ), inserted_region AS (
                        INSERT INTO regions (code, name, geometry, reference_year)
                        SELECT 'SYN-R', 'TEST Synthetic Region', ST_Multi(ST_Buffer(geometry, 5000)), 2026
                        FROM center
                        ON CONFLICT (code) DO UPDATE SET geometry = EXCLUDED.geometry
                        RETURNING id
                    ), inserted_department AS (
                        INSERT INTO departments (region_id, code, name, geometry, reference_year)
                        SELECT id, 'SYN-D', 'TEST Synthetic Department',
                               ST_Multi(ST_Buffer(center.geometry, 4000)), 2026
                        FROM inserted_region, center
                        ON CONFLICT (code) DO UPDATE SET
                            region_id = EXCLUDED.region_id,
                            geometry = EXCLUDED.geometry
                        RETURNING id
                    ), inserted_commune AS (
                        INSERT INTO communes (
                            department_id, insee_code, name, geometry, reference_year
                        )
                        SELECT id, 'SYN-C', 'TEST Synthetic Commune',
                               ST_Multi(ST_Buffer(center.geometry, 3000)), 2026
                        FROM inserted_department, center
                        ON CONFLICT (insee_code) DO UPDATE SET
                            department_id = EXCLUDED.department_id,
                            geometry = EXCLUDED.geometry
                        RETURNING id
                    )
                    INSERT INTO iris (commune_id, code_iris, name, geometry, reference_year)
                    SELECT id, 'SYN-IRIS', 'TEST Synthetic IRIS',
                           ST_Multi(ST_Buffer(center.geometry, 1000)), 2026
                    FROM inserted_commune, center
                    ON CONFLICT (code_iris) DO UPDATE SET
                        commune_id = EXCLUDED.commune_id,
                        geometry = EXCLUDED.geometry
                    """
                ),
                {"latitude": LATITUDE, "longitude": LONGITUDE},
            )
    finally:
        await engine.dispose()


async def delete_synthetic_hierarchy() -> None:
    engine = create_database_engine()
    try:
        async with engine.begin() as connection:
            await connection.execute(text("DELETE FROM locations WHERE source_id = 'SYN-BAN'"))
            await connection.execute(text("DELETE FROM iris WHERE code_iris = 'SYN-IRIS'"))
            await connection.execute(text("DELETE FROM communes WHERE insee_code = 'SYN-C'"))
            await connection.execute(text("DELETE FROM departments WHERE code = 'SYN-D'"))
            await connection.execute(text("DELETE FROM regions WHERE code = 'SYN-R'"))
    finally:
        await engine.dispose()


async def with_synthetic_hierarchy(action):
    await insert_synthetic_hierarchy()
    try:
        return await action()
    finally:
        await delete_synthetic_hierarchy()


def test_point_inside_commune_and_iris() -> None:
    async def resolve():
        return await GeographyService().resolve(LATITUDE, LONGITUDE)

    geography = asyncio.run(with_synthetic_hierarchy(resolve))

    assert geography.region and geography.region.code == "SYN-R"
    assert geography.department and geography.department.code == "SYN-D"
    assert geography.commune and geography.commune.insee_code == "SYN-C"
    assert geography.iris and geography.iris.code == "SYN-IRIS"


def test_point_near_boundary_is_resolved_deterministically() -> None:
    async def resolve_twice():
        service = GeographyService()
        first = await service.resolve(LATITUDE, LONGITUDE + 0.039)
        second = await service.resolve(LATITUDE, LONGITUDE + 0.039)
        return first, second

    first, second = asyncio.run(with_synthetic_hierarchy(resolve_twice))

    assert first == second
    assert first.commune and first.commune.insee_code == "SYN-C"


def test_point_outside_every_geometry_returns_empty_hierarchy() -> None:
    geography = asyncio.run(GeographyService().resolve(51.5074, -0.1278))

    assert geography.region is None
    assert geography.department is None
    assert geography.commune is None
    assert geography.iris is None


def test_invalid_geometry_can_be_repaired() -> None:
    async def verify() -> tuple[bool, bool, int]:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                row = (
                    await connection.execute(
                        text(
                            """
                            WITH invalid AS (
                                SELECT ST_GeomFromText(
                                    'POLYGON((0 0, 10 10, 10 0, 0 10, 0 0))',
                                    2154
                                ) AS geometry
                            )
                            SELECT
                                ST_IsValid(geometry),
                                ST_IsValid(ST_MakeValid(geometry)),
                                ST_SRID(ST_MakeValid(geometry))
                            FROM invalid
                            """
                        )
                    )
                ).one()
                return row[0], row[1], row[2]
        finally:
            await engine.dispose()

    was_valid, is_valid, srid = asyncio.run(verify())

    assert was_valid is False
    assert is_valid is True
    assert srid == 2154


def test_wgs84_point_is_transformed_to_epsg_2154() -> None:
    async def verify() -> tuple[int, bool]:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                row = (
                    await connection.execute(
                        text(
                            """
                            SELECT
                                ST_SRID(transformed),
                                ST_X(transformed) BETWEEN 600000 AND 700000
                            FROM (
                                SELECT ST_Transform(
                                    ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326),
                                    2154
                                ) AS transformed
                            ) AS point
                            """
                        ),
                        {"latitude": LATITUDE, "longitude": LONGITUDE},
                    )
                ).one()
                return row[0], row[1]
        finally:
            await engine.dispose()

    srid, plausible_x = asyncio.run(verify())

    assert srid == 2154
    assert plausible_x is True


def test_location_is_attached_to_commune_and_iris() -> None:
    async def save():
        return await LocationService().create_from_geocoding(
            GeocodingCandidate(
                provider_id="SYN-PROVIDER",
                ban_id="SYN-BAN",
                label="TEST Synthetic Address",
                latitude=LATITUDE,
                longitude=LONGITUDE,
            )
        )

    location = asyncio.run(with_synthetic_hierarchy(save))

    assert location.commune_id is not None
    assert location.iris_id is not None
    assert location.geography and location.geography.commune
    assert location.geography.commune.insee_code == "SYN-C"
    assert location.geography.iris and location.geography.iris.code == "SYN-IRIS"