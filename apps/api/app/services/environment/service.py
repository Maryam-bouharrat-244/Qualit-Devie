from typing import Any

from sqlalchemy import text

from app.db.session import create_database_engine
from app.services.environment.air_quality import AirQualityService
from app.services.environment.noise import NoiseService
from app.services.environment.risks import RiskService
from app.services.environment.schemas import (
    EnvironmentResult,
    EnvironmentalObservation,
    EnvironmentalSource,
)


class LocationNotFoundError(Exception):
    pass


ENVIRONMENT_SQL = text(
    """
    WITH requested_point AS (
        SELECT ST_Transform(
            ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326),
            2154
        ) AS geometry
    )
    SELECT
        observation.category,
        observation.phenomenon,
        observation.indicator,
        observation.value_numeric,
        observation.value_text,
        observation.unit,
        observation.status,
        observation.data_quality,
        observation.observation_date,
        observation.period_start,
        observation.period_end,
        observation.method,
        observation.original_classification,
        GeometryType(observation.geometry),
        CASE
            WHEN GeometryType(observation.geometry) IN ('POINT', 'MULTIPOINT')
            THEN ST_Distance(observation.geometry, point.geometry)
            ELSE NULL
        END AS distance_m,
        source.source_code,
        source.provider,
        source.dataset_name,
        source.source_url,
        source.license,
        source.reference_year,
        observation.metadata
    FROM environmental_observations AS observation
    JOIN environmental_sources AS source ON source.id = observation.source_id
    CROSS JOIN requested_point AS point
    WHERE
        ST_Intersects(observation.geometry, point.geometry)
        OR (
            observation.category = 'air_quality'
            AND GeometryType(observation.geometry) IN ('POINT', 'MULTIPOINT')
            AND ST_DWithin(observation.geometry, point.geometry, 50000)
        )
        OR (
            observation.category = 'technological_risk'
            AND GeometryType(observation.geometry) IN ('POINT', 'MULTIPOINT')
            AND ST_DWithin(observation.geometry, point.geometry, 10000)
        )
    ORDER BY observation.category, distance_m NULLS FIRST, source.reference_year DESC
    """
)

LOCATION_SQL = text(
    """
    SELECT latitude, longitude
    FROM locations
    WHERE id = :location_id
    """
)


def observation_from_row(row: tuple[Any, ...]) -> EnvironmentalObservation:
    return EnvironmentalObservation(
        category=row[0],
        phenomenon=row[1],
        indicator=row[2],
        value=row[3],
        text=row[4],
        unit=row[5],
        status=row[6],
        data_quality=row[7],
        observation_date=row[8],
        period_start=row[9],
        period_end=row[10],
        method=row[11],
        original_classification=row[12],
        geometry_type=row[13],
        distance_m=float(row[14]) if row[14] is not None else None,
        source=EnvironmentalSource(
            code=row[15],
            provider=row[16],
            dataset_name=row[17],
            source_url=row[18],
            license=row[19],
            reference_year=row[20],
        ),
        metadata=row[21],
    )


class EnvironmentService:
    def __init__(self) -> None:
        self._air_quality = AirQualityService()
        self._noise = NoiseService()
        self._risks = RiskService()

    async def resolve(self, latitude: float, longitude: float) -> EnvironmentResult:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                rows = (await connection.execute(
                    ENVIRONMENT_SQL,
                    {"latitude": latitude, "longitude": longitude},
                )).all()
        finally:
            await engine.dispose()

        observations = [observation_from_row(tuple(row)) for row in rows]
        return EnvironmentResult(
            latitude=latitude,
            longitude=longitude,
            air_quality=self._air_quality.resolve(observations),
            noise=self._noise.resolve(observations),
            natural_risks=self._risks.resolve(observations, "natural_risk"),
            technological_risks=self._risks.resolve(observations, "technological_risk"),
        )

    async def for_location(self, location_id: int) -> EnvironmentResult:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                row = (await connection.execute(
                    LOCATION_SQL,
                    {"location_id": location_id},
                )).one_or_none()
        finally:
            await engine.dispose()

        if row is None:
            raise LocationNotFoundError(location_id)
        return await self.resolve(row[0], row[1])