from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import create_database_engine
from app.services.amenities.schemas import (
    CATEGORIES,
    SUMMARY_RADII_M,
    AmenitiesResult,
    AmenityItem,
    CategorySummary,
    SubcategorySummary,
)


class LocationNotFoundError(Exception):
    pass


NEARBY_SQL = text(
    """
    WITH requested_point AS (
        SELECT ST_Transform(
            ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326),
            2154
        ) AS geometry
    )
    SELECT
        amenity.source,
        amenity.source_id,
        amenity.category,
        amenity.subcategory,
        amenity.name,
        amenity.address,
        amenity.postcode,
        amenity.city,
        amenity.latitude,
        amenity.longitude,
        amenity.website,
        amenity.phone,
        amenity.reference_date,
        ST_Distance(amenity.geometry, point.geometry) AS distance_m
    FROM amenities AS amenity
    CROSS JOIN requested_point AS point
    WHERE ST_DWithin(amenity.geometry, point.geometry, :radius_m)
      AND (
        CAST(:category AS TEXT) IS NULL
        OR amenity.category = CAST(:category AS TEXT)
        OR amenity.subcategory = CAST(:category AS TEXT)
      )
    ORDER BY distance_m
    LIMIT :result_limit
    """
)

LOCATION_SQL = text("SELECT latitude, longitude FROM locations WHERE id = :location_id")


def walking_minutes(distance_m: float) -> float:
    speed = get_settings().amenity_walking_speed_m_per_minute
    return round(distance_m / speed, 1)


def item_from_row(row: tuple) -> AmenityItem:
    distance = float(row[13])
    return AmenityItem(
        source=row[0],
        source_id=row[1],
        category=row[2],
        subcategory=row[3],
        name=row[4],
        address=row[5],
        postcode=row[6],
        city=row[7],
        latitude=float(row[8]),
        longitude=float(row[9]),
        distance_m=round(distance, 1),
        walking_minutes=walking_minutes(distance),
        website=row[10],
        phone=row[11],
        reference_date=row[12],
    )


def summarize(items: list[AmenityItem]) -> list[CategorySummary]:
    by_category: dict[str, dict[str, list[AmenityItem]]] = {}
    for item in items:
        by_category.setdefault(item.category, {}).setdefault(item.subcategory, []).append(item)

    summaries: list[CategorySummary] = []
    for category in CATEGORIES:
        subcategory_items = by_category.get(category, {})
        subcategories: list[SubcategorySummary] = []
        for subcategory, entries in sorted(subcategory_items.items()):
            nearest = min(entries, key=lambda entry: entry.distance_m)
            counts = {
                radius: sum(1 for entry in entries if entry.distance_m <= radius)
                for radius in SUMMARY_RADII_M
            }
            subcategories.append(
                SubcategorySummary(
                    subcategory=subcategory,
                    nearest_distance_m=nearest.distance_m,
                    nearest_name=nearest.name,
                    nearest_walking_minutes=nearest.walking_minutes,
                    counts_by_radius=counts,
                )
            )
        summaries.append(
            CategorySummary(
                category=category,
                status="available" if subcategories else "not_available",
                subcategories=subcategories,
            )
        )
    return summaries


class AmenityService:
    async def nearby(
        self,
        latitude: float,
        longitude: float,
        radius_m: int,
        category: str | None,
        result_limit: int,
    ) -> list[AmenityItem]:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                rows = (
                    await connection.execute(
                        NEARBY_SQL,
                        {
                            "latitude": latitude,
                            "longitude": longitude,
                            "radius_m": radius_m,
                            "category": category,
                            "result_limit": result_limit,
                        },
                    )
                ).all()
        finally:
            await engine.dispose()
        return [item_from_row(tuple(row)) for row in rows]

    async def resolve(self, latitude: float, longitude: float) -> AmenitiesResult:
        settings = get_settings()
        radius = settings.amenity_summary_radius_m
        items = await self.nearby(
            latitude,
            longitude,
            radius_m=radius,
            category=None,
            result_limit=10000,
        )
        return AmenitiesResult(
            latitude=latitude,
            longitude=longitude,
            max_radius_m=radius,
            categories=summarize(items),
        )

    async def for_location(self, location_id: int) -> AmenitiesResult:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                row = (
                    await connection.execute(LOCATION_SQL, {"location_id": location_id})
                ).one_or_none()
        finally:
            await engine.dispose()
        if row is None:
            raise LocationNotFoundError(location_id)
        return await self.resolve(row[0], row[1])
