import asyncio

from sqlalchemy import text

from app.db.session import create_database_engine
from app.services.geocoding.schemas import GeocodingCandidate
from app.services.locations import LocationService

TEST_BAN_ID = "TEST-BAN-PERSISTENCE"


async def verify_ban_location_persistence() -> tuple[int, str, str, bool]:
    candidate = GeocodingCandidate(
        provider_id="TEST-PROVIDER-ID",
        ban_id=TEST_BAN_ID,
        label="TEST BAN Address",
        house_number="1",
        street_name="Rue de test",
        postcode="00000",
        city="TEST Commune",
        latitude=48.8555,
        longitude=2.36041,
        score=1,
    )
    stored = await LocationService().create_from_geocoding(candidate)
    engine = create_database_engine()
    try:
        async with engine.begin() as connection:
            row = (
                await connection.execute(
                    text(
                        """
                        SELECT
                            ST_SRID(geometry),
                            source,
                            source_id,
                            ST_DWithin(
                                geometry,
                                ST_Transform(
                                    ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326),
                                    2154
                                ),
                                0.01
                            )
                        FROM locations
                        WHERE id = :location_id
                        """
                    ),
                    {
                        "location_id": stored.id,
                        "longitude": candidate.longitude,
                        "latitude": candidate.latitude,
                    },
                )
            ).one()
            await connection.execute(
                text("DELETE FROM locations WHERE id = :location_id"),
                {"location_id": stored.id},
            )
            return row[0], row[1], row[2], row[3]
    finally:
        await engine.dispose()


def test_ban_location_is_transformed_to_epsg_2154_and_saved() -> None:
    srid, source, source_id, same_position = asyncio.run(verify_ban_location_persistence())

    assert srid == 2154
    assert source == "BAN"
    assert source_id == TEST_BAN_ID
    assert same_position is True