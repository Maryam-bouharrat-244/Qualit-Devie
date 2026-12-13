from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel

from app.api.dependencies import get_environment_service
from app.services.environment.schemas import EnvironmentResult, EnvironmentSection
from app.services.environment.service import EnvironmentService, LocationNotFoundError

router = APIRouter(prefix="/api/v1", tags=["environment"])


class SourceResponse(BaseModel):
    code: str
    provider: str
    dataset_name: str
    source_url: str
    license: str
    reference_year: int


class ObservationResponse(BaseModel):
    phenomenon: str
    indicator: str | None
    value: float | None
    text: str | None
    unit: str | None
    status: str
    data_quality: str | None
    observation_date: date | None
    period_start: date | None
    period_end: date | None
    method: str | None
    original_classification: str | None
    geometry_type: str
    distance_m: float | None
    source: SourceResponse
    metadata: dict[str, Any]


class SectionResponse(BaseModel):
    status: str
    observations: list[ObservationResponse]

    @classmethod
    def from_section(cls, section: EnvironmentSection) -> "SectionResponse":
        return cls(
            status=section.status,
            observations=[
                ObservationResponse(
                    **{
                        **observation.__dict__,
                        "source": SourceResponse(**observation.source.__dict__),
                    }
                )
                for observation in section.observations
            ],
        )


class EnvironmentResponse(BaseModel):
    latitude: float
    longitude: float
    air_quality: SectionResponse
    noise: SectionResponse
    natural_risks: SectionResponse
    technological_risks: SectionResponse

    @classmethod
    def from_result(cls, result: EnvironmentResult) -> "EnvironmentResponse":
        return cls(
            latitude=result.latitude,
            longitude=result.longitude,
            air_quality=SectionResponse.from_section(result.air_quality),
            noise=SectionResponse.from_section(result.noise),
            natural_risks=SectionResponse.from_section(result.natural_risks),
            technological_risks=SectionResponse.from_section(result.technological_risks),
        )


@router.get("/environment/resolve", response_model=EnvironmentResponse)
async def resolve_environment(
    latitude: Annotated[float, Query(ge=-90, le=90)],
    longitude: Annotated[float, Query(ge=-180, le=180)],
    service: Annotated[EnvironmentService, Depends(get_environment_service)],
) -> EnvironmentResponse:
    return EnvironmentResponse.from_result(await service.resolve(latitude, longitude))


@router.get("/locations/{location_id}/environment", response_model=EnvironmentResponse)
async def get_location_environment(
    location_id: Annotated[int, Path(gt=0)],
    service: Annotated[EnvironmentService, Depends(get_environment_service)],
) -> EnvironmentResponse:
    try:
        result = await service.for_location(location_id)
    except LocationNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found") from error
    return EnvironmentResponse.from_result(result)