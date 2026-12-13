import asyncio
import os
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.dependencies import get_geocoding_service
from app.main import app
from app.services.geocoding.geoplateforme import (
    GeocodingRateLimitError,
    GeocodingServiceUnavailableError,
    GeoplateformeClient,
)
from app.services.geocoding.schemas import GeocodingCandidate, GeocodingResult

OFFICIAL_GEOCODING_URL = "https://data.geopf.fr/geocodage/search"
SELECTION_ID = UUID("a878a55d-dd94-40da-815f-f053e0915c11")
PROVIDER_PAYLOAD = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [2.36041, 48.8555]},
            "properties": {
                "label": "10 Rue de Rivoli 75004 Paris",
                "score": 0.9701581818181818,
                "housenumber": "10",
                "id": "75104_8249_00010",
                "banId": "10ee511a-2616-4186-948f-ab4ae0dffab4",
                "postcode": "75004",
                "city": "Paris",
                "street": "Rue de Rivoli",
                "_type": "address",
            },
        }
    ],
}


def make_client(handler: httpx.MockTransport) -> GeoplateformeClient:
    return GeoplateformeClient(
        api_url=OFFICIAL_GEOCODING_URL,
        timeout_seconds=2,
        result_limit=5,
        transport=handler,
    )


def test_provider_response_is_normalized() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["q"] == "10 rue de Rivoli Paris"
        assert request.url.params["index"] == "address"
        assert request.url.params["limit"] == "5"
        return httpx.Response(200, json=PROVIDER_PAYLOAD)

    candidates = asyncio.run(
        make_client(httpx.MockTransport(handler)).search("10 rue de Rivoli Paris")
    )

    assert candidates == [
        GeocodingCandidate(
            provider_id="75104_8249_00010",
            ban_id="10ee511a-2616-4186-948f-ab4ae0dffab4",
            label="10 Rue de Rivoli 75004 Paris",
            house_number="10",
            street_name="Rue de Rivoli",
            postcode="75004",
            city="Paris",
            latitude=48.8555,
            longitude=2.36041,
            score=0.9701581818181818,
        )
    ]


def test_provider_response_without_results() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, json={"type": "FeatureCollection", "features": []})
    )

    assert asyncio.run(make_client(transport).search("adresse inconnue")) == []


def test_provider_server_error() -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(500))

    with pytest.raises(GeocodingServiceUnavailableError):
        asyncio.run(make_client(transport).search("10 rue de Rivoli Paris"))


def test_provider_rate_limit_is_not_retried() -> None:
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(429)

    with pytest.raises(GeocodingRateLimitError):
        asyncio.run(
            make_client(httpx.MockTransport(handler)).search("10 rue de Rivoli Paris")
        )

    assert call_count == 1


def test_provider_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out", request=request)

    with pytest.raises(GeocodingServiceUnavailableError):
        asyncio.run(
            make_client(httpx.MockTransport(handler)).search("10 rue de Rivoli Paris")
        )


def test_candidate_validates_coordinate_ranges() -> None:
    with pytest.raises(ValidationError):
        GeocodingCandidate(
            label="TEST invalid",
            latitude=120,
            longitude=2.3,
        )


class FakeGeocodingService:
    def __init__(self, results: list[GeocodingResult]) -> None:
        self.results = results
        self.received_query: str | None = None

    async def search(self, query: str) -> list[GeocodingResult]:
        self.received_query = query
        return self.results


def test_search_endpoint_returns_internal_contract() -> None:
    result = GeocodingResult(
        selection_id=SELECTION_ID,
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
    service = FakeGeocodingService([result])
    app.dependency_overrides[get_geocoding_service] = lambda: service
    try:
        response = TestClient(app).get(
            "/api/v1/geocoding/search",
            params={"q": "  10 rue de Rivoli Paris  "},
        )
    finally:
        app.dependency_overrides.pop(get_geocoding_service, None)

    assert response.status_code == 200
    assert service.received_query == "10 rue de Rivoli Paris"
    assert response.json()["results"][0]["selection_id"] == str(SELECTION_ID)
    assert "properties" not in response.json()["results"][0]


def test_search_endpoint_rejects_empty_query() -> None:
    response = TestClient(app).get("/api/v1/geocoding/search", params={"q": "   "})

    assert response.status_code == 422


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_GEOCODING_TEST") != "1",
    reason="Set RUN_LIVE_GEOCODING_TEST=1 to call the official service",
)
def test_official_geoplateforme_service() -> None:
    candidates = asyncio.run(
        GeoplateformeClient(
            api_url=OFFICIAL_GEOCODING_URL,
            timeout_seconds=5,
            result_limit=1,
        ).search("10 rue de Rivoli Paris")
    )

    assert candidates