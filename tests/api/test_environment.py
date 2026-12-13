from datetime import date

from fastapi.testclient import TestClient

from app.api.dependencies import get_environment_service
from app.main import app
from app.services.environment.air_quality import AirQualityService
from app.services.environment.noise import NoiseService
from app.services.environment.risks import RiskService
from app.services.environment.schemas import (
    EnvironmentResult,
    EnvironmentSection,
    EnvironmentalObservation,
    EnvironmentalSource,
)


SOURCE = EnvironmentalSource(
    code="TEST_SOURCE",
    provider="Producteur officiel de test",
    dataset_name="Jeu synthétique",
    source_url="https://example.test/dataset",
    license="Licence Ouverte 2.0",
    reference_year=2025,
)


def observation(category: str, phenomenon: str, distance_m: float | None = None) -> EnvironmentalObservation:
    return EnvironmentalObservation(
        category=category,
        phenomenon=phenomenon,
        indicator="lden" if category == "noise" else None,
        value=62.5 if category == "noise" else None,
        text="Présence dans la zone" if "risk" in category else None,
        unit="dB" if category == "noise" else None,
        status="available",
        data_quality=None,
        observation_date=None,
        period_start=date(2022, 1, 1),
        period_end=date(2022, 12, 31),
        method="official_zone",
        original_classification="Classe source",
        geometry_type="POLYGON" if distance_m is None else "POINT",
        distance_m=distance_m,
        source=SOURCE,
        metadata={},
    )


class FakeEnvironmentService:
    async def resolve(self, latitude: float, longitude: float) -> EnvironmentResult:
        assert (latitude, longitude) == (48.8566, 2.3522)
        return make_result(latitude, longitude)

    async def for_location(self, location_id: int) -> EnvironmentResult:
        assert location_id == 42
        return make_result(48.8566, 2.3522)


def make_result(latitude: float, longitude: float) -> EnvironmentResult:
    return EnvironmentResult(
        latitude=latitude,
        longitude=longitude,
        air_quality=EnvironmentSection(status="not_available"),
        noise=EnvironmentSection(
            status="available",
            observations=[
                observation("noise", "road"),
                observation("noise", "rail"),
            ],
        ),
        natural_risks=EnvironmentSection(
            status="available",
            observations=[observation("natural_risk", "flood")],
        ),
        technological_risks=EnvironmentSection(
            status="available",
            observations=[observation("technological_risk", "industrial_site", 825.4)],
        ),
    )


def test_domain_services_preserve_missing_and_multiple_observations() -> None:
    observations = [
        observation("noise", "road"),
        observation("noise", "rail"),
        observation("natural_risk", "flood"),
        observation("natural_risk", "radon"),
    ]

    assert AirQualityService().resolve(observations).status == "not_available"
    assert len(NoiseService().resolve(observations).observations) == 2
    assert len(RiskService().resolve(observations, "natural_risk").observations) == 2


def test_environment_endpoints_return_provenance_dates_and_distance() -> None:
    app.dependency_overrides[get_environment_service] = FakeEnvironmentService
    try:
        coordinate_response = TestClient(app).get(
            "/api/v1/environment/resolve?latitude=48.8566&longitude=2.3522"
        )
        location_response = TestClient(app).get("/api/v1/locations/42/environment")
    finally:
        app.dependency_overrides.pop(get_environment_service, None)

    assert coordinate_response.status_code == 200
    assert location_response.status_code == 200
    payload = coordinate_response.json()
    assert payload["air_quality"] == {"status": "not_available", "observations": []}
    assert [item["phenomenon"] for item in payload["noise"]["observations"]] == [
        "road",
        "rail",
    ]
    assert payload["noise"]["observations"][0]["period_start"] == "2022-01-01"
    assert payload["natural_risks"]["observations"][0]["source"]["provider"] == SOURCE.provider
    assert payload["technological_risks"]["observations"][0]["distance_m"] == 825.4