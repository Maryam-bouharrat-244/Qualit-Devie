import asyncio

from sqlalchemy import text

from app.db.session import create_database_engine


async def verify_indicator_persistence() -> tuple[int, float | None, str]:
    engine = create_database_engine()
    try:
        async with engine.begin() as connection:
            iris_id = (
                await connection.execute(text("SELECT id FROM iris ORDER BY id LIMIT 1"))
            ).scalar_one()
            definition_id = (
                await connection.execute(
                    text(
                        """
                        INSERT INTO indicator_definitions (
                            code, category, name, description, unit, source_id,
                            reference_year, geography_level
                        ) VALUES (
                            'test_indicator', 'test', 'TEST Indicator', 'TEST only',
                            'unit', 'TEST', 2022, 'IRIS'
                        )
                        ON CONFLICT (code, source_id, reference_year, geography_level)
                        DO UPDATE SET updated_at = NOW()
                        RETURNING id
                        """
                    )
                )
            ).scalar_one()
            for value in (12.5, 15.0):
                await connection.execute(
                    text(
                        """
                        INSERT INTO indicator_values (
                            indicator_definition_id, iris_id, value_numeric, unit,
                            reference_year, source_id, metadata
                        ) VALUES (
                            :definition_id, :iris_id, :value, 'unit', 2022, 'TEST',
                            '{"source_variable":"TEST_VAR"}'::jsonb
                        )
                        ON CONFLICT (indicator_definition_id, iris_id, reference_year)
                            WHERE iris_id IS NOT NULL
                        DO UPDATE SET value_numeric = EXCLUDED.value_numeric
                        """
                    ),
                    {"definition_id": definition_id, "iris_id": iris_id, "value": value},
                )
            await connection.execute(
                text(
                    """
                    INSERT INTO indicator_values (
                        indicator_definition_id, commune_id, value_numeric, unit,
                        reference_year, source_id, metadata
                    )
                    SELECT :definition_id, commune_id, NULL, 'unit', 2022, 'TEST',
                           '{"availability":"confidential"}'::jsonb
                    FROM iris WHERE id = :iris_id
                    ON CONFLICT (indicator_definition_id, commune_id, reference_year)
                        WHERE commune_id IS NOT NULL
                    DO UPDATE SET value_numeric = EXCLUDED.value_numeric,
                                  metadata = EXCLUDED.metadata
                    """
                ),
                {"definition_id": definition_id, "iris_id": iris_id},
            )
            row = (
                await connection.execute(
                    text(
                        """
                        SELECT
                            COUNT(*) FILTER (WHERE iris_id = :iris_id),
                            MAX(value_numeric) FILTER (WHERE iris_id = :iris_id),
                            MAX(metadata->>'availability') FILTER (WHERE commune_id IS NOT NULL)
                        FROM indicator_values
                        WHERE indicator_definition_id = :definition_id
                        """
                    ),
                    {"definition_id": definition_id, "iris_id": iris_id},
                )
            ).one()
            await connection.execute(
                text("DELETE FROM indicator_definitions WHERE id = :id"),
                {"id": definition_id},
            )
            return row[0], row[1], row[2]
    finally:
        await engine.dispose()


def test_indicator_insert_is_idempotent_and_preserves_confidential_null() -> None:
    count, value, availability = asyncio.run(verify_indicator_persistence())

    assert count == 1
    assert value == 15.0
    assert availability == "confidential"