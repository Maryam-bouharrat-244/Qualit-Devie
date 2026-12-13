from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import get_geocoding_service, get_location_service
from app.api.routes.geography import GeographyResponse
from app.services.geocoding.service import (
    GeocodingSelectionNotFoundError,
    GeocodingService,
)
from app.services.locations import LocationService, StoredLocation

router = APIRouter(prefix="/api/v1/locations", tags=["locations"])


class LocationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selection_id: UUID


class LocationResponse(BaseModel):
    id: int
    ban_id: str | None
    address: str
    house_number: str | None
    street_name: str | None
    postcode: str | None
    city: str | None
    latitude: float
    longitude: float
    commune_id: int | None
    iris_id: int | None
    geography: GeographyResponse | None

    @classmethod
    def from_stored_location(cls, location: StoredLocation) -> "LocationResponse":
        values = location.__dict__.copy()
        geography = values.pop("geography")
        return cls(
            **values,
            geography=GeographyResponse.from_resolved(geography) if geography else None,
        )


@router.post("", response_model=LocationResponse, status_code=status.HTTP_201_CREATED)
async def create_location(
    payload: LocationCreateRequest,
    geocoding_service: Annotated[GeocodingService, Depends(get_geocoding_service)],
    location_service: Annotated[LocationService, Depends(get_location_service)],
) -> LocationResponse:
    try:
        candidate = await geocoding_service.get_selection(payload.selection_id)
    except GeocodingSelectionNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Geocoding selection was not found or has expired",
        ) from error

    try:
        location = await location_service.create_from_geocoding(candidate)
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Location storage is unavailable",
        ) from error

    return LocationResponse.from_stored_location(location)