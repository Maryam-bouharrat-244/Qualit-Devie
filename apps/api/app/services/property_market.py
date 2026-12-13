from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import text

from app.db.session import create_database_engine


class IrisNotFoundError(Exception):
    pass


class LocationNotFoundError(Exception):
    pass


class LocationWithoutIrisError(Exception):
    pass


class CommuneNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class PropertyStatistics:
    transaction_count: int
    median_sale_value: float
    median_price_per_sqm: float | None
    average_price_per_sqm: float | None
    lower_quartile_price_per_sqm: float | None
    upper_quartile_price_per_sqm: float | None
    average_built_surface: float | None


@dataclass(frozen=True)
class AnnualPropertyMarket:
    reference_year: int
    all_properties: PropertyStatistics | None
    apartments: PropertyStatistics | None
    houses: PropertyStatistics | None
    lands: PropertyStatistics | None
    others: PropertyStatistics | None
    price_evolution_percent: float | None
    apartment_share_percent: float | None
    house_share_percent: float | None


@dataclass(frozen=True)
class PropertyMarketPeriod:
    period_type: str
    period_start: date
    period_end: date
    reference_year: int
    all_properties: PropertyStatistics | None
    apartments: PropertyStatistics | None
    houses: PropertyStatistics | None
    lands: PropertyStatistics | None
    others: PropertyStatistics | None


@dataclass(frozen=True)
class IrisPropertyMarket:
    code: str
    name: str | None
    years: list[AnnualPropertyMarket]
    periods: list[PropertyMarketPeriod] = field(default_factory=list)


@dataclass(frozen=True)
class CommuneAnnualMarket:
    reference_year: int
    all_properties: PropertyStatistics | None
    apartments: PropertyStatistics | None
    houses: PropertyStatistics | None


@dataclass(frozen=True)
class CommunePropertyMarket:
    insee_code: str
    name: str
    years: list[CommuneAnnualMarket]


COMMUNE_MARKET_SQL = text(
    """
    SELECT
        communes.insee_code,
        communes.name,
        statistics.reference_year,
        statistics.period_type,
        statistics.period_start,
        statistics.period_end,
        statistics.property_type,
        statistics.transaction_count,
        statistics.median_sale_value,
        statistics.median_price_per_sqm,
        statistics.average_price_per_sqm,
        statistics.lower_quartile_price_per_sqm,
        statistics.upper_quartile_price_per_sqm,
        statistics.average_built_surface
    FROM communes
    LEFT JOIN property_market_statistics AS statistics
        ON statistics.commune_id = communes.id
       AND statistics.period_type = 'year'
       AND statistics.property_type IN ('all', 'apartment', 'house')
    WHERE communes.insee_code = :insee_code
    ORDER BY statistics.reference_year DESC
    """
)


PROPERTY_MARKET_SQL = text(
    """
    SELECT
        iris.code_iris,
        iris.name,
        statistics.reference_year,
        statistics.period_type,
        statistics.period_start,
        statistics.period_end,
        statistics.property_type,
        statistics.transaction_count,
        statistics.median_sale_value,
        statistics.median_price_per_sqm,
        statistics.average_price_per_sqm,
        statistics.lower_quartile_price_per_sqm,
        statistics.upper_quartile_price_per_sqm,
        statistics.average_built_surface
    FROM iris
    LEFT JOIN property_market_statistics AS statistics ON statistics.iris_id = iris.id
    WHERE iris.code_iris = :iris_code
    ORDER BY statistics.period_start, statistics.period_type, statistics.property_type
    """
)


def statistics_from_row(row: tuple) -> PropertyStatistics:
    return PropertyStatistics(
        transaction_count=row[7],
        median_sale_value=float(row[8]),
        median_price_per_sqm=float(row[9]) if row[9] is not None else None,
        average_price_per_sqm=float(row[10]) if row[10] is not None else None,
        lower_quartile_price_per_sqm=float(row[11]) if row[11] is not None else None,
        upper_quartile_price_per_sqm=float(row[12]) if row[12] is not None else None,
        average_built_surface=float(row[13]) if row[13] is not None else None,
    )


class PropertyMarketService:
    async def for_commune(self, insee_code: str) -> CommunePropertyMarket:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                rows = (await connection.execute(COMMUNE_MARKET_SQL, {"insee_code": insee_code})).all()
        finally:
            await engine.dispose()

        if not rows:
            raise CommuneNotFoundError(insee_code)

        by_year: dict[int, dict[str, PropertyStatistics]] = {}
        for row in rows:
            if row[2] is None:
                continue
            by_year.setdefault(row[2], {})[row[6]] = statistics_from_row(row)
        years = [
            CommuneAnnualMarket(
                reference_year=year,
                all_properties=values.get("all"),
                apartments=values.get("apartment"),
                houses=values.get("house"),
            )
            for year, values in sorted(by_year.items(), reverse=True)
        ]
        return CommunePropertyMarket(insee_code=rows[0][0], name=rows[0][1], years=years)

    async def for_iris(self, iris_code: str) -> IrisPropertyMarket:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                rows = (await connection.execute(PROPERTY_MARKET_SQL, {"iris_code": iris_code})).all()
        finally:
            await engine.dispose()

        if not rows:
            raise IrisNotFoundError(iris_code)

        by_period: dict[tuple[str, date, date], dict[str, PropertyStatistics]] = {}
        for row in rows:
            if row[2] is None:
                continue
            by_period.setdefault((row[3], row[4], row[5]), {})[row[6]] = statistics_from_row(row)

        periods = [
            PropertyMarketPeriod(
                period_type=period_type,
                period_start=period_start,
                period_end=period_end,
                reference_year=period_start.year,
                all_properties=values.get("all"),
                apartments=values.get("apartment"),
                houses=values.get("house"),
                lands=values.get("land"),
                others=values.get("other"),
            )
            for (period_type, period_start, period_end), values in sorted(
                by_period.items(), reverse=True
            )
        ]

        previous_median: float | None = None
        years: list[AnnualPropertyMarket] = []
        annual_periods = [period for period in reversed(periods) if period.period_type == "year"]
        for period in annual_periods:
            reference_year = period.reference_year
            values = by_period[(period.period_type, period.period_start, period.period_end)]
            all_properties = values.get("all")
            apartments = values.get("apartment")
            houses = values.get("house")
            current_median = all_properties.median_price_per_sqm if all_properties else None
            evolution = None
            if previous_median and current_median is not None:
                evolution = (current_median / previous_median - 1) * 100
            if current_median is not None:
                previous_median = current_median

            apartment_share = None
            house_share = None
            if apartments and houses:
                typed_total = apartments.transaction_count + houses.transaction_count
                apartment_share = apartments.transaction_count / typed_total * 100
                house_share = houses.transaction_count / typed_total * 100
            years.append(
                AnnualPropertyMarket(
                    reference_year=reference_year,
                    all_properties=all_properties,
                    apartments=apartments,
                    houses=houses,
                    lands=values.get("land"),
                    others=values.get("other"),
                    price_evolution_percent=evolution,
                    apartment_share_percent=apartment_share,
                    house_share_percent=house_share,
                )
            )
        years.reverse()
        return IrisPropertyMarket(code=rows[0][0], name=rows[0][1], years=years, periods=periods)

    async def for_location(self, location_id: int) -> IrisPropertyMarket:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                row = (
                    await connection.execute(
                        text(
                            """
                            SELECT iris.code_iris
                            FROM locations
                            LEFT JOIN iris ON iris.id = locations.iris_id
                            WHERE locations.id = :location_id
                            """
                        ),
                        {"location_id": location_id},
                    )
                ).one_or_none()
        finally:
            await engine.dispose()

        if row is None:
            raise LocationNotFoundError(location_id)
        if row[0] is None:
            raise LocationWithoutIrisError(location_id)
        return await self.for_iris(row[0])