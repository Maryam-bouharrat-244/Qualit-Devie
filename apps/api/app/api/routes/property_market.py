from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from pydantic import BaseModel

from app.api.dependencies import get_property_market_service
from app.services.property_market import (
    AnnualPropertyMarket,
    CommuneNotFoundError,
    CommunePropertyMarket,
    IrisNotFoundError,
    IrisPropertyMarket,
    LocationNotFoundError,
    LocationWithoutIrisError,
    PropertyMarketService,
    PropertyMarketPeriod,
    PropertyStatistics,
)

router = APIRouter(prefix="/api/v1", tags=["property-market"])


class IrisSummary(BaseModel):
    code: str
    name: str | None


class PropertyStatisticsResponse(BaseModel):
    transaction_count: int
    median_sale_value: float
    median_price_per_sqm: float | None
    average_price_per_sqm: float | None
    lower_quartile_price_per_sqm: float | None
    upper_quartile_price_per_sqm: float | None
    average_built_surface: float | None

    @classmethod
    def from_statistics(cls, statistics: PropertyStatistics | None) -> "PropertyStatisticsResponse | None":
        return cls(**statistics.__dict__) if statistics else None


class AnnualPropertyMarketResponse(BaseModel):
    reference_year: int
    all_properties: PropertyStatisticsResponse | None
    apartments: PropertyStatisticsResponse | None
    houses: PropertyStatisticsResponse | None
    lands: PropertyStatisticsResponse | None
    others: PropertyStatisticsResponse | None
    price_evolution_percent: float | None
    apartment_share_percent: float | None
    house_share_percent: float | None

    @classmethod
    def from_market(cls, market: AnnualPropertyMarket) -> "AnnualPropertyMarketResponse":
        return cls(
            reference_year=market.reference_year,
            all_properties=PropertyStatisticsResponse.from_statistics(market.all_properties),
            apartments=PropertyStatisticsResponse.from_statistics(market.apartments),
            houses=PropertyStatisticsResponse.from_statistics(market.houses),
            lands=PropertyStatisticsResponse.from_statistics(market.lands),
            others=PropertyStatisticsResponse.from_statistics(market.others),
            price_evolution_percent=market.price_evolution_percent,
            apartment_share_percent=market.apartment_share_percent,
            house_share_percent=market.house_share_percent,
        )


class PropertyMarketPeriodResponse(BaseModel):
    period_type: str
    period_start: date
    period_end: date
    reference_year: int
    all_properties: PropertyStatisticsResponse | None
    apartments: PropertyStatisticsResponse | None
    houses: PropertyStatisticsResponse | None
    lands: PropertyStatisticsResponse | None
    others: PropertyStatisticsResponse | None

    @classmethod
    def from_period(cls, period: PropertyMarketPeriod) -> "PropertyMarketPeriodResponse":
        return cls(
            period_type=period.period_type,
            period_start=period.period_start,
            period_end=period.period_end,
            reference_year=period.reference_year,
            all_properties=PropertyStatisticsResponse.from_statistics(period.all_properties),
            apartments=PropertyStatisticsResponse.from_statistics(period.apartments),
            houses=PropertyStatisticsResponse.from_statistics(period.houses),
            lands=PropertyStatisticsResponse.from_statistics(period.lands),
            others=PropertyStatisticsResponse.from_statistics(period.others),
        )


class PropertyMarketResponse(BaseModel):
    iris: IrisSummary
    years: list[AnnualPropertyMarketResponse]
    periods: list[PropertyMarketPeriodResponse]

    @classmethod
    def from_market(cls, market: IrisPropertyMarket) -> "PropertyMarketResponse":
        return cls(
            iris=IrisSummary(code=market.code, name=market.name),
            years=[AnnualPropertyMarketResponse.from_market(year) for year in market.years],
            periods=[PropertyMarketPeriodResponse.from_period(period) for period in market.periods],
        )


class CommuneAnnualMarketResponse(BaseModel):
    reference_year: int
    all_properties: PropertyStatisticsResponse | None
    apartments: PropertyStatisticsResponse | None
    houses: PropertyStatisticsResponse | None


class CommunePropertyMarketResponse(BaseModel):
    insee_code: str
    name: str
    years: list[CommuneAnnualMarketResponse]

    @classmethod
    def from_market(cls, market: CommunePropertyMarket) -> "CommunePropertyMarketResponse":
        return cls(
            insee_code=market.insee_code,
            name=market.name,
            years=[
                CommuneAnnualMarketResponse(
                    reference_year=year.reference_year,
                    all_properties=PropertyStatisticsResponse.from_statistics(year.all_properties),
                    apartments=PropertyStatisticsResponse.from_statistics(year.apartments),
                    houses=PropertyStatisticsResponse.from_statistics(year.houses),
                )
                for year in market.years
            ],
        )


@router.get("/communes/{insee_code}/property-market", response_model=CommunePropertyMarketResponse)
async def get_commune_property_market(
    insee_code: Annotated[str, Path(pattern=r"^[0-9][0-9AB][0-9]{3}$")],
    service: Annotated[PropertyMarketService, Depends(get_property_market_service)],
) -> CommunePropertyMarketResponse:
    try:
        market = await service.for_commune(insee_code)
    except CommuneNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Commune not found") from error
    return CommunePropertyMarketResponse.from_market(market)


@router.get("/iris/{iris_code}/real-estate", response_model=PropertyMarketResponse)
@router.get("/iris/{iris_code}/property-market", response_model=PropertyMarketResponse)
async def get_iris_property_market(
    iris_code: Annotated[str, Path(pattern=r"^[0-9A-Z]{9}$")],
    service: Annotated[PropertyMarketService, Depends(get_property_market_service)],
) -> PropertyMarketResponse:
    try:
        market = await service.for_iris(iris_code)
    except IrisNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="IRIS not found") from error
    return PropertyMarketResponse.from_market(market)


@router.get("/locations/{location_id}/real-estate", response_model=PropertyMarketResponse)
@router.get("/locations/{location_id}/property-market", response_model=PropertyMarketResponse)
async def get_location_property_market(
    location_id: Annotated[int, Path(gt=0)],
    service: Annotated[PropertyMarketService, Depends(get_property_market_service)],
) -> PropertyMarketResponse:
    try:
        market = await service.for_location(location_id)
    except LocationNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Location not found") from error
    except LocationWithoutIrisError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Location is not attached to an IRIS",
        ) from error
    return PropertyMarketResponse.from_market(market)