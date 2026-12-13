from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import get_geocoding_service
from app.services.geocoding.geoplateforme import (
    GeocodingProviderError,
    GeocodingRateLimitError,
    GeocodingServiceUnavailableError,
)
from app.services.geocoding.schemas import GeocodingSearchResponse
from app.services.geocoding.service import GeocodingService

router = APIRouter(prefix="/api/v1/geocoding", tags=["geocoding"])


@router.get("/search", response_model=GeocodingSearchResponse)
async def search_address(
    q: Annotated[str, Query(min_length=3, max_length=200)],
    service: Annotated[GeocodingService, Depends(get_geocoding_service)],
) -> GeocodingSearchResponse:
    query = q.strip()
    if len(query) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Address query must contain at least 3 non-whitespace characters",
        )

    try:
        results = await service.search(query)
    except GeocodingRateLimitError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Geocoding rate limit reached; retry later",
        ) from error
    except GeocodingServiceUnavailableError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Geocoding service is unavailable",
        ) from error
    except GeocodingProviderError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid response from geocoding service",
        ) from error

    return GeocodingSearchResponse(results=results)