from fastapi.testclient import TestClient

from app.api.dependencies import get_geography_service
from app.main import app
from app.services.geography.schemas import (
    CommuneMatch,
    DepartmentMatch,
    IrisMatch,
    RegionMatch,
    ResolvedGeography,
)


class FakeGeographyService:
    async def resolve(self, latitude: float, longitude: float) -> ResolvedGeography:
        assert latitude == 48.8555
        assert longitude == 2.36041
        return ResolvedGeography(
            region=RegionMatch(1, "TEST-R", "TEST Region"),
            department=DepartmentMatch(2, "TEST-D", "TEST Department"),
            commune=CommuneMatch(3, "TEST-C", "TEST Commune"),
            iris=IrisMatch(4, "TEST-I", "TEST IRIS"),
        )


class EmptyGeographyService:
    async def resolve(self, latitude: float, longitude: float) -> ResolvedGeography:
        return ResolvedGeography(region=None, department=None, commune=None, iris=None)


def test_resolve_endpoint_returns_internal_hierarchy() -> None:
    app.dependency_overrides[get_geography_service] = FakeGeographyService
    try:
        response = TestClient(app).get(
            "/api/v1/geography/resolve",
            params={"latitude": 48.8555, "longitude": 2.36041},
        )
    finally:
        app.dependency_overrides.pop(get_geography_service, None)

    assert response.status_code == 200
    assert response.json() == {
        "region": {"code": "TEST-R", "name": "TEST Region"},
        "department": {"code": "TEST-D", "name": "TEST Department"},
        "commune": {"insee_code": "TEST-C", "name": "TEST Commune"},
        "iris": {"code": "TEST-I", "name": "TEST IRIS"},
    }


def test_resolve_endpoint_validates_coordinates() -> None:
    response = TestClient(app).get(
        "/api/v1/geography/resolve",
        params={"latitude": 91, "longitude": 2.36041},
    )

    assert response.status_code == 422


def test_resolve_endpoint_returns_explicit_empty_hierarchy() -> None:
    app.dependency_overrides[get_geography_service] = EmptyGeographyService
    try:
        response = TestClient(app).get(
            "/api/v1/geography/resolve",
            params={"latitude": 0, "longitude": 0},
        )
    finally:
        app.dependency_overrides.pop(get_geography_service, None)

    assert response.status_code == 200
    assert response.json() == {
        "region": None,
        "department": None,
        "commune": None,
        "iris": None,
    }