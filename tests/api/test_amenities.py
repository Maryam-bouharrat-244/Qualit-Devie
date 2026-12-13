from datetime import date

from fastapi.testclient import TestClient

from app.api.dependencies import get_amenity_service
from app.main import app
from app.services.amenities.schemas import (
    AmenitiesResult,
    AmenityItem,
    CategorySummary,
    SubcategorySummary,
)
from app.services.amenities.service import summarize, walking_minutes


def item(subcategory: str, category: str, distance_m: float) -> AmenityItem:
    return AmenityItem(
        source="OPENSTREETMAP",
        source_id=f"node/{int(distance_m)}",
        category=category,
        subcategory=subcategory,
        name=f"{subcategory}-{int(distance_m)}",
        address=None,
        postcode=None,
        city=None,
        latitude=48.8566,
        longitude=2.3522,
        distance_m=distance_m,
        walking_minutes=round(distance_m / 80, 1),
        website=None,
        phone=None,
        reference_date=date(2026, 9, 5),
    )


def test_walking_minutes_uses_configurable_speed() -> None:
    assert walking_minutes(800) == 10.0


def test_summarize_counts_by_radius_and_reports_nearest() -> None:
    items = [
        item("pharmacy", "health", 120),
        item("pharmacy", "health", 640),
        item("bakery", "food", 250),
    ]

    summaries = {summary.category: summary for summary in summarize(items)}

    health = summaries["health"]
    assert health.status == "available"
    pharmacy = health.subcategories[0]
    assert pharmacy.nearest_distance_m == 120
    assert pharmacy.counts_by_radius[300] == 1
    assert pharmacy.counts_by_radius[1000] == 2
    assert summaries["transport"].status == "not_available"


class FakeAmenityService:
    async def nearby(self, latitude, longitude, radius_m, category, result_limit):
        assert (latitude, longitude) == (48.8566, 2.3522)
        return [item("pharmacy", "health", 120), item("bakery", "food", 250)]

    async def for_location(self, location_id):
        assert location_id == 42
        return AmenitiesResult(
            latitude=48.8566,
            longitude=2.3522,
            max_radius_m=2000,
            categories=[
                CategorySummary(
                    category="health",
                    status="available",
                    subcategories=[
                        SubcategorySummary(
                            subcategory="pharmacy",
                            nearest_distance_m=120,
                            nearest_name="Pharmacie",
                            nearest_walking_minutes=1.5,
                            counts_by_radius={300: 1, 500: 1, 1000: 1, 2000: 1},
                        )
                    ],
                ),
                CategorySummary(category="transport", status="not_available"),
            ],
        )


def test_amenities_endpoints_return_distances_and_summaries() -> None:
    app.dependency_overrides[get_amenity_service] = FakeAmenityService
    try:
        client = TestClient(app)
        nearby = client.get(
            "/api/v1/amenities/nearby?latitude=48.8566&longitude=2.3522&radius_m=500&category=pharmacy"
        )
        location = client.get("/api/v1/locations/42/amenities")
        transport = client.get("/api/v1/locations/42/transport")
    finally:
        app.dependency_overrides.pop(get_amenity_service, None)

    assert nearby.status_code == 200
    nearby_payload = nearby.json()
    assert nearby_payload["count"] == 2
    assert nearby_payload["amenities"][0]["distance_m"] == 120

    assert location.status_code == 200
    location_payload = location.json()
    health = next(c for c in location_payload["categories"] if c["category"] == "health")
    assert health["subcategories"][0]["counts_by_radius"]["1000"] == 1

    assert transport.status_code == 200
    assert transport.json()["status"] == "not_available"
