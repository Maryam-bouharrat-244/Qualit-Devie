from dataclasses import dataclass
from typing import Any

from sqlalchemy import text

from app.db.session import create_database_engine


class IrisNotFoundError(Exception):
    pass


class LocationNotFoundError(Exception):
    pass


class LocationWithoutIrisError(Exception):
    pass


@dataclass(frozen=True)
class IndicatorObservation:
    code: str
    name: str
    description: str
    value: float | None
    unit: str
    reference_year: int
    source_id: str
    is_imputed: bool
    metadata: dict[str, Any]


@dataclass(frozen=True)
class IrisIndicators:
    code: str
    name: str | None
    categories: dict[str, list[IndicatorObservation]]


INDICATORS_SQL = text(
    """
    SELECT
        iris.code_iris,
        iris.name,
        definition.category,
        definition.code,
        definition.name,
        definition.description,
        value.value_numeric,
        value.unit,
        value.reference_year,
        value.source_id,
        value.is_imputed,
        value.metadata
    FROM iris
    LEFT JOIN indicator_values AS value ON value.iris_id = iris.id
    LEFT JOIN indicator_definitions AS definition
      ON definition.id = value.indicator_definition_id
    WHERE iris.code_iris = :iris_code
    ORDER BY definition.category, definition.code
    """
)


class IndicatorService:
    async def for_iris(self, iris_code: str) -> IrisIndicators:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                rows = (await connection.execute(INDICATORS_SQL, {"iris_code": iris_code})).all()
        finally:
            await engine.dispose()

        if not rows:
            raise IrisNotFoundError(iris_code)

        categories: dict[str, list[IndicatorObservation]] = {}
        for row in rows:
            if row[2] is None:
                continue
            categories.setdefault(row[2], []).append(
                IndicatorObservation(
                    code=row[3],
                    name=row[4],
                    description=row[5],
                    value=row[6],
                    unit=row[7],
                    reference_year=row[8],
                    source_id=row[9],
                    is_imputed=row[10],
                    metadata=row[11],
                )
            )
        return IrisIndicators(code=rows[0][0], name=rows[0][1], categories=categories)

    async def for_location(self, location_id: int) -> IrisIndicators:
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