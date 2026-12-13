from fastapi.testclient import TestClient

from app.api.dependencies import get_property_market_service
from app.main import app
from app.services.property_market import (
    AnnualPropertyMarket,
    CommuneAnnualMarket,
    CommuneNotFoundError,
    CommunePropertyMarket,
    IrisPropertyMarket,
    PropertyStatistics,
)


def statistics(count: int, median: float) -> PropertyStatistics:
    return PropertyStatistics(
        transaction_count=count,
        median_sale_value=350000.0,
        median_price_per_sqm=median,
        average_price_per_sqm=median + 100.0,
        lower_quartile_price_per_sqm=median - 500.0,
        upper_quartile_price_per_sqm=median + 500.0,
        average_built_surface=42.5,
    )


class FakePropertyMarketService:
    async def for_iris(self, iris_code: str) -> IrisPropertyMarket:
        assert iris_code == "751041404"
        return make_market()

    async def for_location(self, location_id: int) -> IrisPropertyMarket:
        assert location_id == 42
        return make_market()

    async def for_commune(self, insee_code: str) -> CommunePropertyMarket:
        if insee_code != "34301":
            raise CommuneNotFoundError(insee_code)
        return CommunePropertyMarket(
            insee_code="34301",
            name="Sète",
            years=[
                CommuneAnnualMarket(
                    reference_year=2025,
                    all_properties=statistics(900, 3400.0),
                    apartments=statistics(700, 3500.0),
                    houses=None,
                )
            ],
        )


def make_market() -> IrisPropertyMarket:
    return IrisPropertyMarket(
        code="751041404",
        name="Saint-Gervais 4",
        years=[
            AnnualPropertyMarket(
                reference_year=2024,
                all_properties=statistics(20, 12000.0),
                apartments=statistics(15, 12500.0),
                houses=statistics(5, 10500.0),
                lands=None,
                others=None,
                price_evolution_percent=3.2,
                apartment_share_percent=75.0,
                house_share_percent=25.0,
            )
        ],
    )


def test_get_aggregate_property_market_by_iris_and_location() -> None:
    app.dependency_overrides[get_property_market_service] = FakePropertyMarketService
    try:
        iris_response = TestClient(app).get("/api/v1/iris/751041404/real-estate")
        location_response = TestClient(app).get("/api/v1/locations/42/real-estate")
    finally:
        app.dependency_overrides.pop(get_property_market_service, None)

    assert iris_response.status_code == 200
    assert location_response.status_code == 200
    assert iris_response.json()["years"][0]["all_properties"]["median_price_per_sqm"] == 12000.0
    assert iris_response.json()["years"][0]["apartment_share_percent"] == 75.0
    assert iris_response.json()["periods"] == []
    assert "mutation_id" not in iris_response.text


def test_get_commune_property_market() -> None:
    app.dependency_overrides[get_property_market_service] = FakePropertyMarketService
    try:
        client = TestClient(app)
        found = client.get("/api/v1/communes/34301/property-market")
        missing = client.get("/api/v1/communes/99999/property-market")
        invalid = client.get("/api/v1/communes/abc/property-market")
    finally:
        app.dependency_overrides.pop(get_property_market_service, None)

    assert found.status_code == 200
    body = found.json()
    assert body["name"] == "Sète"
    assert body["years"][0]["all_properties"]["median_price_per_sqm"] == 3400.0
    assert body["years"][0]["houses"] is None
    assert missing.status_code == 404
    assert invalid.status_code == 422