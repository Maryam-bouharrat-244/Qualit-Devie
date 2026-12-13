import httpx
from pydantic import ValidationError

from app.services.geocoding.schemas import (
    GeocodingCandidate,
    ProviderFeatureCollection,
)


class GeocodingProviderError(Exception):
    """Base error raised when the provider cannot return usable results."""


class GeocodingRateLimitError(GeocodingProviderError):
    pass


class GeocodingServiceUnavailableError(GeocodingProviderError):
    pass


class GeocodingInvalidResponseError(GeocodingProviderError):
    pass


class GeoplateformeClient:
    def __init__(
        self,
        api_url: str,
        timeout_seconds: float,
        result_limit: int,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_url = api_url
        self._timeout = httpx.Timeout(timeout_seconds)
        self._result_limit = result_limit
        self._transport = transport

    async def search(self, query: str) -> list[GeocodingCandidate]:
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.get(
                    self._api_url,
                    params={
                        "q": query,
                        "index": "address",
                        "limit": self._result_limit,
                        "autocomplete": "0",
                    },
                )
        except httpx.TimeoutException as error:
            raise GeocodingServiceUnavailableError("Geocoding request timed out") from error
        except httpx.RequestError as error:
            raise GeocodingServiceUnavailableError("Geocoding service is unavailable") from error

        if response.status_code == 429:
            raise GeocodingRateLimitError("Geocoding service rate limit reached")
        if response.status_code in {400, 404} or response.status_code >= 500:
            raise GeocodingServiceUnavailableError(
                f"Geocoding service returned HTTP {response.status_code}"
            )
        if response.is_error:
            raise GeocodingProviderError(
                f"Unexpected geocoding response HTTP {response.status_code}"
            )

        try:
            payload = ProviderFeatureCollection.model_validate(response.json())
        except (ValueError, ValidationError) as error:
            raise GeocodingInvalidResponseError("Invalid geocoding response") from error

        candidates: list[GeocodingCandidate] = []
        for feature in payload.features:
            properties = feature.properties
            if properties.provider_type not in {None, "address"}:
                continue
            longitude, latitude = feature.geometry.coordinates
            candidates.append(
                GeocodingCandidate(
                    provider_id=properties.id,
                    ban_id=properties.ban_id,
                    label=properties.label,
                    house_number=properties.housenumber,
                    street_name=properties.street,
                    postcode=properties.postcode,
                    city=properties.city,
                    latitude=latitude,
                    longitude=longitude,
                    score=(
                        properties.score
                        if properties.score is not None
                        else properties.legacy_score
                    ),
                )
            )
        return candidates