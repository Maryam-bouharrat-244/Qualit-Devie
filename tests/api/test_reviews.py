from datetime import UTC, datetime
from uuid import UUID

from fastapi.testclient import TestClient

from app.api.dependencies import get_review_service
from app.main import app
from app.services.reviews.schemas import RatingAverage, ReviewCategoryRating, ReviewItem, ReviewPage, ReviewSummary
from app.services.reviews.service import IrisNotFoundError

REVIEW_ID = UUID("00000000-0000-0000-0000-000000000001")


def review() -> ReviewItem:
    return ReviewItem(
        id=REVIEW_ID,
        iris_code="751041404",
        overall_rating=4,
        title="Quartier vivant",
        body="Un témoignage suffisamment détaillé sur la vie quotidienne du quartier.",
        residence_status="resident",
        published_at=datetime(2026, 10, 1, tzinfo=UTC),
        category_ratings=[ReviewCategoryRating(category_code="transport", rating=5)],
    )


class FakeReviewService:
    async def list_published(self, iris_code, page, page_size, category, rating):
        if iris_code == "unknown":
            raise IrisNotFoundError(iris_code)
        assert (page, page_size, category, rating) == (2, 10, "transport", 4)
        return ReviewPage(items=[review()], page=page, page_size=page_size, total=11)

    async def summary(self, iris_code):
        if iris_code == "unknown":
            raise IrisNotFoundError(iris_code)
        return ReviewSummary(
            published_count=2,
            overall_average=4.5,
            rating_distribution={1: 0, 2: 0, 3: 0, 4: 1, 5: 1},
            categories={"transport": RatingAverage(count=2, average=4.5)},
            latest_published_at=datetime(2026, 10, 1, tzinfo=UTC),
        )


def test_published_reviews_support_pagination_and_filters() -> None:
    app.dependency_overrides[get_review_service] = FakeReviewService
    try:
        response = TestClient(app).get(
            "/api/v1/iris/751041404/reviews?page=2&page_size=10&category=transport&rating=4"
        )
    finally:
        app.dependency_overrides.pop(get_review_service, None)

    assert response.status_code == 200
    assert response.json()["total"] == 11
    assert response.json()["items"][0]["id"] == str(REVIEW_ID)


def test_review_summary_and_missing_iris() -> None:
    app.dependency_overrides[get_review_service] = FakeReviewService
    try:
        client = TestClient(app)
        summary = client.get("/api/v1/iris/751041404/reviews/summary")
        missing = client.get("/api/v1/iris/unknown/reviews")
    finally:
        app.dependency_overrides.pop(get_review_service, None)

    assert summary.status_code == 200
    assert summary.json()["overall_average"] == 4.5
    assert missing.status_code == 404


def test_private_writes_are_rejected_without_authentication() -> None:
    client = TestClient(app)
    payload = {
        "overall_rating": 4,
        "title": "Quartier vivant",
        "body": "Un témoignage suffisamment détaillé sur la vie quotidienne du quartier.",
        "residence_status": "resident",
        "user_id": "attacker-controlled",
    }
    response = client.post("/api/v1/iris/751041404/reviews", json=payload)
    report = client.post(f"/api/v1/reviews/{REVIEW_ID}/reports", json={"reason": "spam"})

    assert response.status_code == 401
    assert report.status_code == 401