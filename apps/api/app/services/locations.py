from dataclasses import dataclass

from sqlalchemy import text

from app.db.session import create_database_engine
from app.services.geocoding.schemas import GeocodingCandidate
from app.services.geography.schemas import ResolvedGeography
from app.services.geography.service import GeographyService


@dataclass(frozen=True)
class StoredLocation:
    id: int
    ban_id: str | None
    address: str
    house_number: str | None
    street_name: str | None
    postcode: str | None
    city: str | None
    latitude: float
    longitude: float
    commune_id: int | None
    iris_id: int | None
    geography: ResolvedGeography | None = None


class LocationService:
    def __init__(self, geography_service: GeographyService | None = None) -> None:
        self._geography_service = geography_service or GeographyService()

    async def create_from_geocoding(self, candidate: GeocodingCandidate) -> StoredLocation:
        engine = create_database_engine()
        try:
            async with engine.begin() as connection:
                geography = await self._geography_service.resolve_with_connection(
                    connection,
                    candidate.latitude,
                    candidate.longitude,
                )
                result = await connection.execute(
                    text(
                        """
                        WITH transformed_point AS (
                            SELECT ST_Transform(
                                ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326),
                                2154
                            ) AS geometry
                        )
                        INSERT INTO locations (
                            ban_id,
                            address,
                            house_number,
                            street_name,
                            postcode,
                            city,
                            latitude,
                            longitude,
                            geometry,
                            commune_id,
                            iris_id,
                            source,
                            source_id
                        )
                        SELECT
                            CAST(:ban_id AS VARCHAR(255)),
                            :address,
                            :house_number,
                            :street_name,
                            :postcode,
                            :city,
                            :latitude,
                            :longitude,
                            point.geometry,
                            :commune_id,
                            :iris_id,
                            'BAN',
                            COALESCE(
                                CAST(:ban_id AS VARCHAR(255)),
                                CAST(:provider_id AS VARCHAR(255))
                            )
                        FROM transformed_point AS point
                        RETURNING
                            id,
                            ban_id,
                            address,
                            house_number,
                            street_name,
                            postcode,
                            city,
                            latitude,
                            longitude,
                            commune_id,
                            iris_id
                        """
                    ),
                    {
                        "provider_id": candidate.provider_id,
                        "ban_id": candidate.ban_id,
                        "address": candidate.label,
                        "house_number": candidate.house_number,
                        "street_name": candidate.street_name,
                        "postcode": candidate.postcode,
                        "city": candidate.city,
                        "latitude": candidate.latitude,
                        "longitude": candidate.longitude,
                        "commune_id": geography.commune.id if geography.commune else None,
                        "iris_id": geography.iris.id if geography.iris else None,
                    },
                )
                row = result.one()
                return StoredLocation(*row, geography=geography)
        finally:
            await engine.dispose()