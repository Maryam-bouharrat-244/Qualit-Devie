from uuid import UUID

from fastapi.testclient import TestClient

from app.api.dependencies import get_geocoding_service, get_location_service
from app.main import app
from app.services.geocoding.schemas import GeocodingCandidate
from app.services.locations import StoredLocation

SELECTION_ID = UUID("a878a55d-dd94-40da-815f-f053e0915c11")
CANDIDATE = GeocodingCandidate(
    provider_id="75104_8249_00010",
    ban_id="10ee511a-2616-4186-948f-ab4ae0dffab4",
    label="10 Rue de Rivoli 75004 Paris",
    house_number="10",
    street_name="Rue de Rivoli",
    postcode="75004",
    city="Paris",
    latitude=48.8555,
    longitude=2.36041,
    score=0.97,
)


class FakeGeocodingService:
    async def get_selection(self, selection_id: UUID) -> GeocodingCandidate:
        assert selection_id == SELECTION_ID
        return CANDIDATE


class FakeLocationService:
    async def create_from_geocoding(self, candidate: GeocodingCandidate) -> StoredLocation:
        assert candidate == CANDIDATE
        return StoredLocation(
            id=42,
            ban_id=candidate.ban_id,
            address=candidate.label,
            house_number=candidate.house_number,
            street_name=candidate.street_name,
            postcode=candidate.postcode,
            city=candidate.city,
            latitude=candidate.latitude,
            longitude=candidate.longitude,
            commune_id=None,
            iris_id=None,
        )


def test_create_location_from_server_selection() -> None:
    app.dependency_overrides[get_geocoding_service] = FakeGeocodingService
    app.dependency_overrides[get_location_service] = FakeLocationService
    try:
        response = TestClient(app).post(
            "/api/v1/locations",
            json={"selection_id": str(SELECTION_ID)},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    assert response.json()["id"] == 42
    assert response.json()["ban_id"] == CANDIDATE.ban_id


def test_create_location_rejects_frontend_coordinates() -> None:
    response = TestClient(app).post(
        "/api/v1/locations",
        json={
            "selection_id": str(SELECTION_ID),
            "latitude": 0,
            "longitude": 0,
        },
    )

    assert response.status_code == 422