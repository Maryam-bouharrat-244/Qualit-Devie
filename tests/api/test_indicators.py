from fastapi.testclient import TestClient

from app.api.dependencies import get_indicator_service
from app.main import app
from app.services.indicators import IndicatorObservation, IrisIndicators


class FakeIndicatorService:
    async def for_iris(self, iris_code: str) -> IrisIndicators:
        assert iris_code == "751041404"
        return make_indicators()

    async def for_location(self, location_id: int) -> IrisIndicators:
        assert location_id == 42
        return make_indicators()


def make_indicators() -> IrisIndicators:
    return IrisIndicators(
        code="751041404",
        name="Saint-Gervais 4",
        categories={
            "population": [
                IndicatorObservation(
                    code="population_total",
                    name="Population",
                    description="Population totale",
                    value=1792.0,
                    unit="personnes",
                    reference_year=2022,
                    source_id="INSEE_RP_POP_2022",
                    is_imputed=False,
                    metadata={"source_variable": "P22_POP", "geography_year": 2024},
                )
            ]
        },
    )


def test_get_indicators_by_iris_and_location() -> None:
    app.dependency_overrides[get_indicator_service] = FakeIndicatorService
    try:
        iris_response = TestClient(app).get("/api/v1/iris/751041404/indicators")
        location_response = TestClient(app).get("/api/v1/locations/42/indicators")
    finally:
        app.dependency_overrides.pop(get_indicator_service, None)

    assert iris_response.status_code == 200
    assert location_response.status_code == 200
    assert iris_response.json()["categories"]["population"][0]["value"] == 1792.0
    assert iris_response.json()["categories"]["population"][0]["metadata"]["source_variable"] == "P22_POP"