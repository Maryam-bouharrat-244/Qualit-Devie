from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.api.dependencies import get_geography_service
from app.services.geography.schemas import ResolvedGeography
from app.services.geography.service import GeographyService

router = APIRouter(prefix="/api/v1/geography", tags=["geography"])


class RegionResponse(BaseModel):
    code: str
    name: str


class DepartmentResponse(BaseModel):
    code: str
    name: str


class CommuneResponse(BaseModel):
    insee_code: str
    name: str


class IrisResponse(BaseModel):
    code: str
    name: str | None


class GeographyResponse(BaseModel):
    region: RegionResponse | None
    department: DepartmentResponse | None
    commune: CommuneResponse | None
    iris: IrisResponse | None

    @classmethod
    def from_resolved(cls, geography: ResolvedGeography) -> "GeographyResponse":
        return cls(
            region=(
                RegionResponse(code=geography.region.code, name=geography.region.name)
                if geography.region
                else None
            ),
            department=(
                DepartmentResponse(
                    code=geography.department.code,
                    name=geography.department.name,
                )
                if geography.department
                else None
            ),
            commune=(
                CommuneResponse(
                    insee_code=geography.commune.insee_code,
                    name=geography.commune.name,
                )
                if geography.commune
                else None
            ),
            iris=(
                IrisResponse(code=geography.iris.code, name=geography.iris.name)
                if geography.iris
                else None
            ),
        )


@router.get("/resolve", response_model=GeographyResponse)
async def resolve_geography(
    latitude: Annotated[float, Query(ge=-90, le=90)],
    longitude: Annotated[float, Query(ge=-180, le=180)],
    service: Annotated[GeographyService, Depends(get_geography_service)],
) -> GeographyResponse:
    geography = await service.resolve(latitude, longitude)
    return GeographyResponse.from_resolved(geography)