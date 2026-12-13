from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel

from app.api.dependencies import get_amenity_service
from app.core.config import get_settings
from app.services.amenities.amenities import category_summary
from app.services.amenities.schemas import (
    AmenitiesResult,
    AmenityItem,
    CategorySummary,
    SubcategorySummary,
)
from app.services.amenities.service import AmenityService, LocationNotFoundError

router = APIRouter(prefix="/api/v1", tags=["amenities"])


class AmenityResponse(BaseModel):
    source: str
    source_id: str
    category: str
    subcategory: str
    name: str | None
    address: str | None
    postcode: str | None
    city: str | None
    latitude: float
    longitude: float
    distance_m: float
    walking_minutes: float | None
    website: str | None
    phone: str | None
    reference_date: date

    @classmethod
    def from_item(cls, item: AmenityItem) -> "AmenityResponse":
        return cls(**item.__dict__)


class NearbyResponse(BaseModel):
    latitude: float
    longitude: float
    radius_m: int
    category: str | None
    count: int
    amenities: list[AmenityResponse]


class SubcategorySummaryResponse(BaseModel):
    subcategory: str
    nearest_distance_m: float | None
    nearest_name: str | None
    nearest_walking_minutes: float | None
    counts_by_radius: dict[int, int]

    @classmethod
    def from_summary(cls, summary: SubcategorySummary) -> "SubcategorySummaryResponse":
        return cls(**summary.__dict__)


class CategorySummaryResponse(BaseModel):
    category: str
    status: str
    subcategories: list[SubcategorySummaryResponse]

    @classmethod
    def from_summary(cls, summary: CategorySummary) -> "CategorySummaryResponse":
        return cls(
            category=summary.category,
            status=summary.status,
            subcategories=[
                SubcategorySummaryResponse.from_summary(entry) for entry in summary.subcategories
            ],
        )


class AmenitiesResponse(BaseModel):
    latitude: float
    longitude: float
    max_radius_m: int
    categories: list[CategorySummaryResponse]

    @classmethod
    def from_result(cls, result: AmenitiesResult) -> "AmenitiesResponse":
        return cls(
            latitude=result.latitude,
            longitude=result.longitude,
            max_radius_m=result.max_radius_m,
            categories=[
                CategorySummaryResponse.from_summary(summary) for summary in result.categories
            ],
        )


@router.get("/amenities/nearby", response_model=NearbyResponse)
async def amenities_nearby(
    latitude: Annotated[float, Query(ge=-90, le=90)],
    longitude: Annotated[float, Query(ge=-180, le=180)],
    service: Annotated[AmenityService, Depends(get_amenity_service)],
    radius_m: Annotated[int | None, Query(ge=1)] = None,
    category: Annotated[str | None, Query(max_length=50)] = None,
) -> NearbyResponse:
    settings = get_settings()
    effective_radius = radius_m or settings.amenity_nearby_default_radius_m
    if effective_radius > settings.amenity_nearby_max_radius_m:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"radius_m must not exceed {settings.amenity_nearby_max_radius_m}",
        )
    items = await service.nearby(
        latitude,
        longitude,
        radius_m=effective_radius,
        category=category,
        result_limit=settings.amenity_nearby_result_limit,
    )
    return NearbyResponse(
        latitude=latitude,
        longitude=longitude,
        radius_m=effective_radius,
        category=category,
        count=len(items),
        amenities=[AmenityResponse.from_item(item) for item in items],
    )


@router.get("/locations/{location_id}/amenities", response_model=AmenitiesResponse)
async def location_amenities(
    location_id: Annotated[int, Path(gt=0)],
    service: Annotated[AmenityService, Depends(get_amenity_service)],
) -> AmenitiesResponse:
    try:
        result = await service.for_location(location_id)
    except LocationNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found") from error
    return AmenitiesResponse.from_result(result)


@router.get("/amenities/resolve", response_model=AmenitiesResponse)
async def amenities_resolve(
    latitude: Annotated[float, Query(ge=-90, le=90)],
    longitude: Annotated[float, Query(ge=-180, le=180)],
    service: Annotated[AmenityService, Depends(get_amenity_service)],
) -> AmenitiesResponse:
    return AmenitiesResponse.from_result(await service.resolve(latitude, longitude))


async def _location_category(
    location_id: int, service: AmenityService, category: str
) -> CategorySummaryResponse:
    try:
        result = await service.for_location(location_id)
    except LocationNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found") from error
    return CategorySummaryResponse.from_summary(category_summary(result, category))


@router.get("/locations/{location_id}/transport", response_model=CategorySummaryResponse)
async def location_transport(
    location_id: Annotated[int, Path(gt=0)],
    service: Annotated[AmenityService, Depends(get_amenity_service)],
) -> CategorySummaryResponse:
    return await _location_category(location_id, service, "transport")


@router.get("/locations/{location_id}/schools", response_model=CategorySummaryResponse)
async def location_schools(
    location_id: Annotated[int, Path(gt=0)],
    service: Annotated[AmenityService, Depends(get_amenity_service)],
) -> CategorySummaryResponse:
    return await _location_category(location_id, service, "education")


@router.get("/locations/{location_id}/services", response_model=CategorySummaryResponse)
async def location_services(
    location_id: Annotated[int, Path(gt=0)],
    service: Annotated[AmenityService, Depends(get_amenity_service)],
) -> CategorySummaryResponse:
    return await _location_category(location_id, service, "services")
