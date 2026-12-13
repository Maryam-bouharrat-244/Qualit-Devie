from sqlalchemy import text

from app.db.session import create_database_engine
from app.services.reviews.schemas import (
    ModerationQueueItem,
    OwnReview,
    RatingAverage,
    ReviewCategoryRating,
    ReviewItem,
    ReviewPage,
    ReviewSummary,
    ReviewCreateInput,
    ReportCreateInput,
    ReviewSubmission,
)


class IrisNotFoundError(Exception):
    pass


class ReviewNotFoundError(Exception):
    pass


class ReviewRateLimitError(Exception):
    pass


class ReviewDuplicateError(Exception):
    pass


class ReportDuplicateError(Exception):
    pass


class ModerationTransitionError(Exception):
    pass


class ReviewService:
    async def list_own(self, user_id) -> list[OwnReview]:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                rows = (await connection.execute(text("""
                    SELECT r.id, i.code_iris, r.title, r.overall_rating, r.status, r.created_at, r.published_at
                    FROM neighborhood_reviews AS r JOIN iris AS i ON i.id = r.iris_id
                    WHERE r.user_id = :user_id
                    ORDER BY r.created_at DESC LIMIT 50
                """), {"user_id": user_id})).all()
        finally:
            await engine.dispose()
        return [
            OwnReview(id=row[0], iris_code=row[1], title=row[2], overall_rating=row[3],
                      status=row[4], created_at=row[5], published_at=row[6])
            for row in rows
        ]

    async def moderation_queue(self, status: str) -> list[ModerationQueueItem]:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                # Author identity is deliberately not exposed to moderators.
                rows = (await connection.execute(text("""
                    SELECT r.id, i.code_iris, r.title, r.body, r.overall_rating, r.residence_status,
                           r.status, r.created_at, COUNT(rep.id) AS report_count
                    FROM neighborhood_reviews AS r
                    JOIN iris AS i ON i.id = r.iris_id
                    LEFT JOIN review_reports AS rep ON rep.review_id = r.id AND rep.status = 'pending'
                    WHERE r.status = CAST(:status AS VARCHAR)
                    GROUP BY r.id, i.code_iris
                    ORDER BY report_count DESC, r.created_at ASC LIMIT 100
                """), {"status": status})).all()
        finally:
            await engine.dispose()
        return [
            ModerationQueueItem(id=row[0], iris_code=row[1], title=row[2], body=row[3],
                                overall_rating=row[4], residence_status=row[5], status=row[6],
                                created_at=row[7], report_count=int(row[8]))
            for row in rows
        ]

    async def create(self, iris_code: str, user_id, payload: ReviewCreateInput) -> ReviewSubmission:
        engine = create_database_engine()
        try:
            async with engine.begin() as connection:
                iris_id = (await connection.execute(text("SELECT id FROM iris WHERE code_iris = :code"), {"code": iris_code})).scalar_one_or_none()
                if iris_id is None:
                    raise IrisNotFoundError(iris_code)
                recent_count = (await connection.execute(text("""
                    SELECT COUNT(*) FROM neighborhood_reviews
                    WHERE user_id = :user_id AND created_at > NOW() - INTERVAL '24 hours'
                """), {"user_id": user_id})).scalar_one()
                if recent_count >= 3:
                    raise ReviewRateLimitError()
                duplicate = (await connection.execute(text("""
                    SELECT 1 FROM neighborhood_reviews
                    WHERE user_id = :user_id AND iris_id = :iris_id AND body = :body
                      AND created_at > NOW() - INTERVAL '30 days'
                """), {"user_id": user_id, "iris_id": iris_id, "body": payload.body})).scalar_one_or_none()
                if duplicate is not None:
                    raise ReviewDuplicateError()
                review_id = (await connection.execute(text("""
                    INSERT INTO neighborhood_reviews (user_id, iris_id, overall_rating, title, body, residence_status)
                    VALUES (:user_id, :iris_id, :overall_rating, :title, :body, :residence_status)
                    RETURNING id
                """), {"user_id": user_id, "iris_id": iris_id, **payload.model_dump(exclude={"category_ratings"})})).scalar_one()
                for category_rating in payload.category_ratings:
                    await connection.execute(text("""
                        INSERT INTO review_category_ratings (review_id, category_code, rating)
                        VALUES (:review_id, :category_code, :rating)
                    """), {"review_id": review_id, **category_rating.model_dump()})
        finally:
            await engine.dispose()
        return ReviewSubmission(id=review_id, status="pending")

    async def report(self, review_id: str, user_id, payload: ReportCreateInput) -> None:
        engine = create_database_engine()
        try:
            async with engine.begin() as connection:
                exists = (await connection.execute(text("SELECT 1 FROM neighborhood_reviews WHERE id = CAST(:review_id AS uuid)"), {"review_id": review_id})).scalar_one_or_none()
                if exists is None:
                    raise ReviewNotFoundError(review_id)
                duplicate = (await connection.execute(text("""
                    SELECT 1 FROM review_reports WHERE review_id = CAST(:review_id AS uuid) AND reporter_user_id = :user_id
                """), {"review_id": review_id, "user_id": user_id})).scalar_one_or_none()
                if duplicate is not None:
                    raise ReportDuplicateError()
                await connection.execute(text("""
                    INSERT INTO review_reports (review_id, reporter_user_id, reason, details)
                    VALUES (CAST(:review_id AS uuid), :user_id, :reason, :details)
                """), {"review_id": review_id, "user_id": user_id, **payload.model_dump()})
        finally:
            await engine.dispose()

    async def moderate(self, review_id: str, moderator_id, action: str, reason: str | None) -> None:
        transitions = {
            ("pending", "publish"): "published",
            ("pending", "reject"): "rejected",
            ("published", "hide"): "hidden",
            ("hidden", "restore"): "published",
        }
        engine = create_database_engine()
        try:
            async with engine.begin() as connection:
                current_status = (await connection.execute(text("SELECT status FROM neighborhood_reviews WHERE id = CAST(:review_id AS uuid) FOR UPDATE"), {"review_id": review_id})).scalar_one_or_none()
                if current_status is None:
                    raise ReviewNotFoundError(review_id)
                new_status = transitions.get((current_status, action))
                if new_status is None:
                    raise ModerationTransitionError()
                await connection.execute(text("""
                    UPDATE neighborhood_reviews
                    SET status = CAST(:status AS VARCHAR), published_at = CASE WHEN CAST(:status AS VARCHAR) = 'published' THEN COALESCE(published_at, NOW()) ELSE published_at END, updated_at = NOW()
                    WHERE id = CAST(:review_id AS uuid)
                """), {"review_id": review_id, "status": new_status})
                await connection.execute(text("""
                    INSERT INTO review_moderation_events (review_id, moderator_user_id, action, reason)
                    VALUES (CAST(:review_id AS uuid), :moderator_user_id, :action, :reason)
                """), {"review_id": review_id, "moderator_user_id": moderator_id, "action": action, "reason": reason})
        finally:
            await engine.dispose()
    async def list_published(
        self, iris_code: str, page: int, page_size: int, category: str | None, rating: int | None
    ) -> ReviewPage:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                iris_id = (await connection.execute(text("SELECT id FROM iris WHERE code_iris = :code"), {"code": iris_code})).scalar_one_or_none()
                if iris_id is None:
                    raise IrisNotFoundError(iris_code)
                filters = """
                    r.iris_id = :iris_id AND r.status = 'published'
                    AND (CAST(:rating AS INTEGER) IS NULL OR r.overall_rating = CAST(:rating AS INTEGER))
                    AND (CAST(:category AS TEXT) IS NULL OR EXISTS (
                        SELECT 1 FROM review_category_ratings AS filter_rating
                        WHERE filter_rating.review_id = r.id AND filter_rating.category_code = CAST(:category AS TEXT)
                    ))
                """
                params = {"iris_id": iris_id, "rating": rating, "category": category}
                total = (await connection.execute(text(f"SELECT COUNT(*) FROM neighborhood_reviews AS r WHERE {filters}"), params)).scalar_one()
                rows = (await connection.execute(text(f"""
                    SELECT r.id, r.overall_rating, r.title, r.body, r.residence_status, r.published_at
                    FROM neighborhood_reviews AS r WHERE {filters}
                    ORDER BY r.published_at DESC, r.id DESC LIMIT :limit OFFSET :offset
                """), params | {"limit": page_size, "offset": (page - 1) * page_size})).all()
                items = [await self._item(connection, row, iris_code) for row in rows]
        finally:
            await engine.dispose()
        return ReviewPage(items=items, page=page, page_size=page_size, total=total)

    async def get_published(self, review_id: str) -> ReviewItem:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                row = (await connection.execute(text("""
                    SELECT r.id, r.overall_rating, r.title, r.body, r.residence_status, r.published_at, i.code_iris
                    FROM neighborhood_reviews AS r JOIN iris AS i ON i.id = r.iris_id
                    WHERE r.id = CAST(:review_id AS uuid) AND r.status = 'published'
                """), {"review_id": review_id})).one_or_none()
                if row is None:
                    raise ReviewNotFoundError(review_id)
                return await self._item(connection, row[:6], row[6])
        finally:
            await engine.dispose()

    async def summary(self, iris_code: str) -> ReviewSummary:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                iris_id = (await connection.execute(text("SELECT id FROM iris WHERE code_iris = :code"), {"code": iris_code})).scalar_one_or_none()
                if iris_id is None:
                    raise IrisNotFoundError(iris_code)
                aggregate = (await connection.execute(text("""
                    SELECT COUNT(*), AVG(overall_rating), MAX(published_at)
                    FROM neighborhood_reviews WHERE iris_id = :iris_id AND status = 'published'
                """), {"iris_id": iris_id})).one()
                distribution_rows = (await connection.execute(text("""
                    SELECT overall_rating, COUNT(*) FROM neighborhood_reviews
                    WHERE iris_id = :iris_id AND status = 'published' GROUP BY overall_rating
                """), {"iris_id": iris_id})).all()
                category_rows = (await connection.execute(text("""
                    SELECT cr.category_code, COUNT(*), AVG(cr.rating)
                    FROM review_category_ratings AS cr JOIN neighborhood_reviews AS r ON r.id = cr.review_id
                    WHERE r.iris_id = :iris_id AND r.status = 'published' GROUP BY cr.category_code
                """), {"iris_id": iris_id})).all()
        finally:
            await engine.dispose()
        count = int(aggregate[0])
        return ReviewSummary(
            published_count=count,
            overall_average=round(float(aggregate[1]), 2) if count >= 2 else None,
            rating_distribution={rating: next((int(row[1]) for row in distribution_rows if row[0] == rating), 0) for rating in range(1, 6)},
            categories={row[0]: RatingAverage(count=int(row[1]), average=round(float(row[2]), 2) if row[1] >= 2 else None) for row in category_rows},
            latest_published_at=aggregate[2],
        )

    async def _item(self, connection, row, iris_code: str) -> ReviewItem:
        category_rows = (await connection.execute(text("""
            SELECT category_code, rating FROM review_category_ratings WHERE review_id = :review_id ORDER BY category_code
        """), {"review_id": row[0]})).all()
        return ReviewItem(
            id=row[0], iris_code=iris_code, overall_rating=row[1], title=row[2], body=row[3],
            residence_status=row[4], published_at=row[5],
            category_ratings=[ReviewCategoryRating(category_code=rating[0], rating=rating[1]) for rating in category_rows],
        )