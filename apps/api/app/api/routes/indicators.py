from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, status
from pydantic import BaseModel

from app.api.dependencies import get_indicator_service
from app.services.indicators import (
    IndicatorObservation,
    IndicatorService,
    IrisIndicators,
    IrisNotFoundError,
    LocationNotFoundError,
    LocationWithoutIrisError,
)

router = APIRouter(prefix="/api/v1", tags=["indicators"])


class IrisSummary(BaseModel):
    code: str
    name: str | None


class IndicatorResponse(BaseModel):
    code: str
    name: str
    description: str
    value: float | None
    unit: str
    reference_year: int
    source_id: str
    is_imputed: bool
    metadata: dict[str, Any]

    @classmethod
    def from_observation(cls, observation: IndicatorObservation) -> "IndicatorResponse":
        return cls(**observation.__dict__)


class IndicatorsResponse(BaseModel):
    iris: IrisSummary
    categories: dict[str, list[IndicatorResponse]]

    @classmethod
    def from_indicators(cls, indicators: IrisIndicators) -> "IndicatorsResponse":
        return cls(
            iris=IrisSummary(code=indicators.code, name=indicators.name),
            categories={
                category: [IndicatorResponse.from_observation(item) for item in values]
                for category, values in indicators.categories.items()
            },
        )


@router.get("/iris/{iris_code}/indicators", response_model=IndicatorsResponse)
async def get_iris_indicators(
    iris_code: Annotated[str, Path(pattern=r"^[0-9A-Z]{9}$")],
    service: Annotated[IndicatorService, Depends(get_indicator_service)],
) -> IndicatorsResponse:
    try:
        indicators = await service.for_iris(iris_code)
    except IrisNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="IRIS not found") from error
    return IndicatorsResponse.from_indicators(indicators)


@router.get("/locations/{location_id}/indicators", response_model=IndicatorsResponse)
async def get_location_indicators(
    location_id: Annotated[int, Path(gt=0)],
    service: Annotated[IndicatorService, Depends(get_indicator_service)],
) -> IndicatorsResponse:
    try:
        indicators = await service.for_location(location_id)
    except LocationNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found") from error
    except LocationWithoutIrisError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Location is not attached to an IRIS",
        ) from error
    return IndicatorsResponse.from_indicators(indicators)