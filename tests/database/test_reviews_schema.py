import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar

from sqlalchemy import text

from app.db.session import create_database_engine

ResultType = TypeVar("ResultType")


def run_async(coroutine: Coroutine[Any, Any, ResultType]) -> ResultType:
    return asyncio.run(coroutine)


async def fetch_all(statement: str) -> list[tuple[Any, ...]]:
    engine = create_database_engine()
    try:
        async with engine.connect() as connection:
            result = await connection.execute(text(statement))
            return [tuple(row) for row in result]
    finally:
        await engine.dispose()


def test_review_tables_constraints_and_indexes_exist() -> None:
    tables = run_async(fetch_all("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name IN (
            'neighborhood_reviews', 'review_category_ratings', 'review_reports', 'review_moderation_events'
        )
    """))
    constraints = run_async(fetch_all("""
        SELECT conname FROM pg_constraint WHERE conrelid = 'neighborhood_reviews'::regclass
    """))
    indexes = run_async(fetch_all("""
        SELECT indexname FROM pg_indexes WHERE tablename = 'neighborhood_reviews'
    """))

    assert {row[0] for row in tables} == {
        "neighborhood_reviews", "review_category_ratings", "review_reports", "review_moderation_events"
    }
    assert any("overall_rating" in row[0] for row in constraints)
    assert "neighborhood_reviews_iris_published_idx" in {row[0] for row in indexes}