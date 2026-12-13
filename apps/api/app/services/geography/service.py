from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.db.session import create_database_engine
from app.services.geography.schemas import (
    CommuneMatch,
    DepartmentMatch,
    IrisMatch,
    RegionMatch,
    ResolvedGeography,
)

RESOLVE_GEOGRAPHY_SQL = text(
    """
    WITH point AS (
        SELECT ST_Transform(
            ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326),
            2154
        ) AS geometry
    )
    SELECT
        region.id,
        region.code,
        region.name,
        department.id,
        department.code,
        department.name,
        commune.id,
        commune.insee_code,
        commune.name,
        iris.id,
        iris.code_iris,
        iris.name
    FROM point
    LEFT JOIN LATERAL (
        SELECT candidate.id, candidate.department_id, candidate.insee_code, candidate.name
        FROM communes AS candidate
        WHERE candidate.geometry IS NOT NULL
          AND ST_Covers(candidate.geometry, point.geometry)
        ORDER BY ST_Area(candidate.geometry), candidate.insee_code
        LIMIT 1
    ) AS commune ON TRUE
    LEFT JOIN departments AS department ON department.id = commune.department_id
    LEFT JOIN regions AS region ON region.id = department.region_id
    LEFT JOIN LATERAL (
        SELECT candidate.id, candidate.code_iris, candidate.name
        FROM iris AS candidate
        WHERE candidate.commune_id = commune.id
          AND candidate.geometry IS NOT NULL
          AND ST_Covers(candidate.geometry, point.geometry)
        ORDER BY ST_Area(candidate.geometry), candidate.code_iris
        LIMIT 1
    ) AS iris ON TRUE
    """
)


class GeographyService:
    async def resolve(self, latitude: float, longitude: float) -> ResolvedGeography:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                return await self.resolve_with_connection(connection, latitude, longitude)
        finally:
            await engine.dispose()

    async def resolve_with_connection(
        self,
        connection: AsyncConnection,
        latitude: float,
        longitude: float,
    ) -> ResolvedGeography:
        row = (
            await connection.execute(
                RESOLVE_GEOGRAPHY_SQL,
                {"latitude": latitude, "longitude": longitude},
            )
        ).one()

        return ResolvedGeography(
            region=RegionMatch(row[0], row[1], row[2]) if row[0] is not None else None,
            department=(
                DepartmentMatch(row[3], row[4], row[5]) if row[3] is not None else None
            ),
            commune=CommuneMatch(row[6], row[7], row[8]) if row[6] is not None else None,
            iris=IrisMatch(row[9], row[10], row[11]) if row[9] is not None else None,
        )