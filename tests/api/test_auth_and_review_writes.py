import asyncio
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.dependencies import get_auth_service, get_current_actor, get_review_service, require_authenticated_actor
from app.main import app
from app.services.auth.service import AuthenticatedActor
from app.services.auth.service import AuthService, AuthenticationError
from app.db.session import create_database_engine
from app.services.reviews.schemas import ReviewSubmission
from app.services.reviews.service import IrisNotFoundError, ModerationTransitionError

ACTOR = AuthenticatedActor(id=UUID("00000000-0000-0000-0000-000000000010"), email="member@example.com", role="member")
MODERATOR = AuthenticatedActor(id=UUID("00000000-0000-0000-0000-000000000011"), email="moderator@example.com", role="moderator")
REVIEW_ID = UUID("00000000-0000-0000-0000-000000000001")


class FakeAuthService:
    async def register(self, email, password):
        assert email == "member@example.com"
        assert password == "a-long-password"
        return ACTOR, "opaque-token"


class FakeReviewService:
    async def create(self, iris_code, user_id, payload):
        assert iris_code == "751041404"
        assert user_id == ACTOR.id
        assert payload.overall_rating == 4
        return ReviewSubmission(id=REVIEW_ID, status="pending")

    async def report(self, review_id, user_id, payload):
        assert review_id == str(REVIEW_ID)
        assert user_id == ACTOR.id
        assert payload.reason == "spam"

    async def moderate(self, review_id, moderator_id, action, reason):
        assert review_id == str(REVIEW_ID)
        assert moderator_id == MODERATOR.id
        if action == "restore":
            raise ModerationTransitionError()


def review_payload() -> dict:
    return {
        "overall_rating": 4,
        "title": "Quartier vivant",
        "body": "Un témoignage suffisamment détaillé sur la vie quotidienne du quartier.",
        "residence_status": "resident",
        "category_ratings": [{"category_code": "transport", "rating": 5}],
    }


def test_register_returns_an_opaque_bearer_session() -> None:
    app.dependency_overrides[get_auth_service] = FakeAuthService
    try:
        response = TestClient(app).post("/api/v1/auth/register", json={"email": "member@example.com", "password": "a-long-password"})
    finally:
        app.dependency_overrides.pop(get_auth_service, None)

    assert response.status_code == 201
    assert response.json()["access_token"] == "opaque-token"
    assert response.json()["email"] == "member@example.com"


def test_authenticated_user_can_submit_and_report_without_client_user_id() -> None:
    app.dependency_overrides[get_review_service] = FakeReviewService
    app.dependency_overrides[require_authenticated_actor] = lambda: ACTOR
    try:
        client = TestClient(app)
        created = client.post("/api/v1/iris/751041404/reviews", json=review_payload())
        reported = client.post(f"/api/v1/reviews/{REVIEW_ID}/reports", json={"reason": "spam"})
    finally:
        app.dependency_overrides.clear()

    assert created.status_code == 201
    assert created.json()["status"] == "pending"
    assert reported.status_code == 204


def test_writes_require_authentication_and_moderation_requires_role() -> None:
    app.dependency_overrides[get_review_service] = FakeReviewService
    try:
        client = TestClient(app)
        unauthenticated = client.post("/api/v1/iris/751041404/reviews", json=review_payload())
        app.dependency_overrides[get_current_actor] = lambda: ACTOR
        forbidden = client.post(f"/api/v1/reviews/{REVIEW_ID}/moderation", json={"action": "publish"})
        app.dependency_overrides[get_current_actor] = lambda: MODERATOR
        invalid_transition = client.post(f"/api/v1/reviews/{REVIEW_ID}/moderation", json={"action": "restore"})
    finally:
        app.dependency_overrides.clear()

    assert unauthenticated.status_code == 401
    assert forbidden.status_code == 403
    assert invalid_transition.status_code == 409


def test_moderation_queue_and_own_reviews_require_the_right_identity() -> None:
    client = TestClient(app)
    assert client.get("/api/v1/me/reviews").status_code == 401
    assert client.get("/api/v1/moderation/reviews").status_code == 401
    app.dependency_overrides[get_current_actor] = lambda: ACTOR
    try:
        member_queue = client.get("/api/v1/moderation/reviews")
    finally:
        app.dependency_overrides.clear()
    assert member_queue.status_code == 403


def test_auth_service_persists_hashed_session_and_revokes_it() -> None:
    async def scenario() -> None:
        service = AuthService()
        email = "phase9.integration@example.com"
        engine = create_database_engine()
        try:
            async with engine.begin() as connection:
                await connection.execute(text("DELETE FROM users WHERE email = :email"), {"email": email})
            actor, token = await service.register(email, "AsecureValidationPass2026")
            restored = await service.actor_for_token(token)
            assert restored.id == actor.id
            assert restored.email == email
            await service.revoke(token)
            try:
                await service.actor_for_token(token)
            except AuthenticationError:
                pass
            else:
                raise AssertionError("A revoked session must not authenticate")
        finally:
            async with engine.begin() as connection:
                await connection.execute(text("DELETE FROM users WHERE email = :email"), {"email": email})
            await engine.dispose()

    asyncio.run(scenario())

def test_list_published_runs_against_postgres_with_and_without_filters() -> None:
    from app.services.reviews.service import ReviewService

    async def scenario() -> None:
        engine = create_database_engine()
        try:
            async with engine.connect() as connection:
                iris_code = (await connection.execute(text("SELECT code_iris FROM iris LIMIT 1"))).scalar_one()
        finally:
            await engine.dispose()
        service = ReviewService()
        unfiltered = await service.list_published(iris_code, 1, 10, None, None)
        filtered = await service.list_published(iris_code, 1, 10, "transport", 4)
        assert unfiltered.page == 1
        assert filtered.total <= unfiltered.total

    asyncio.run(scenario())


def test_review_lifecycle_runs_against_postgres() -> None:
    from app.services.reviews.schemas import ReportCreateInput, ReviewCreateInput
    from app.services.reviews.service import ReportDuplicateError, ReviewService

    async def scenario() -> None:
        auth = AuthService()
        service = ReviewService()
        emails = ["lifecycle.author@example.com", "lifecycle.moderator@example.com"]
        engine = create_database_engine()

        async def cleanup() -> None:
            async with engine.begin() as connection:
                await connection.execute(
                    text("DELETE FROM neighborhood_reviews WHERE user_id IN (SELECT id FROM users WHERE email = ANY(:emails))"),
                    {"emails": emails},
                )
                await connection.execute(
                    text("DELETE FROM review_moderation_events WHERE moderator_user_id IN (SELECT id FROM users WHERE email = ANY(:emails))"),
                    {"emails": emails},
                )
                await connection.execute(text("DELETE FROM users WHERE email = ANY(:emails)"), {"emails": emails})

        try:
            await cleanup()
            async with engine.connect() as connection:
                iris_code = (await connection.execute(text("SELECT code_iris FROM iris LIMIT 1"))).scalar_one()
            author, _ = await auth.register(emails[0], "AsecureValidationPass2026")
            moderator, _ = await auth.register(emails[1], "AsecureValidationPass2026")

            created = await service.create(iris_code, author.id, ReviewCreateInput(**review_payload()))
            assert created.status == "pending"
            assert all(item.id != created.id for item in (await service.list_published(iris_code, 1, 50, None, None)).items)
            own = await service.list_own(author.id)
            assert [(item.id, item.status) for item in own] == [(created.id, "pending")]
            assert await service.list_own(moderator.id) == []

            await service.report(str(created.id), moderator.id, ReportCreateInput(reason="spam"))
            try:
                await service.report(str(created.id), moderator.id, ReportCreateInput(reason="spam"))
            except ReportDuplicateError:
                pass
            else:
                raise AssertionError("A second report by the same user must be refused")

            queued = next(item for item in await service.moderation_queue("pending") if item.id == created.id)
            assert queued.report_count == 1

            await service.moderate(str(created.id), moderator.id, "publish", None)
            assert (await service.get_published(str(created.id))).id == created.id
            filtered = await service.list_published(iris_code, 1, 50, "transport", None)
            assert any(item.id == created.id for item in filtered.items)

            try:
                await service.moderate(str(created.id), moderator.id, "publish", None)
            except ModerationTransitionError:
                pass
            else:
                raise AssertionError("published -> publish must be refused")

            await service.moderate(str(created.id), moderator.id, "hide", "test")
            assert all(item.id != created.id for item in (await service.list_published(iris_code, 1, 50, None, None)).items)
            assert (await service.list_own(author.id))[0].status == "hidden"
        finally:
            await cleanup()
            await engine.dispose()

    asyncio.run(scenario())


def test_failed_logins_are_recorded_and_rate_limited() -> None:
    import hashlib

    from app.services.auth.service import MAX_FAILED_LOGINS, LoginRateLimitError

    async def scenario() -> None:
        service = AuthService()
        email = "bruteforce.target@example.com"
        unknown = "unknown.account@example.com"
        hashes = [hashlib.sha256(value.encode("utf-8")).hexdigest() for value in (email, unknown)]
        engine = create_database_engine()

        async def cleanup() -> None:
            async with engine.begin() as connection:
                await connection.execute(text("DELETE FROM login_attempts WHERE email_hash = ANY(:hashes)"), {"hashes": hashes})
                await connection.execute(text("DELETE FROM users WHERE email = :email"), {"email": email})

        try:
            await cleanup()
            await service.register(email, "AsecureValidationPass2026")
            for _ in range(MAX_FAILED_LOGINS):
                try:
                    await service.login(email, "wrong-password-value")
                except AuthenticationError:
                    pass
                else:
                    raise AssertionError("A wrong password must not authenticate")
            try:
                await service.login(email, "AsecureValidationPass2026")
            except LoginRateLimitError:
                pass
            else:
                raise AssertionError("The correct password must be refused once the limit is reached")

            try:
                await service.login(unknown, "whatever-password")
            except AuthenticationError:
                pass
            async with engine.connect() as connection:
                stored = (await connection.execute(
                    text("SELECT COUNT(*) FROM login_attempts WHERE email_hash = :h"), {"h": hashes[1]}
                )).scalar_one()
            assert stored == 1
        finally:
            await cleanup()
            await engine.dispose()

    asyncio.run(scenario())


def test_login_route_returns_429_when_rate_limited() -> None:
    from app.services.auth.service import LoginRateLimitError

    class LockedAuthService:
        async def login(self, email, password):
            raise LoginRateLimitError()

    app.dependency_overrides[get_auth_service] = LockedAuthService
    try:
        response = TestClient(app).post(
            "/api/v1/auth/login", json={"email": "member@example.com", "password": "a-long-password"}
        )
    finally:
        app.dependency_overrides.pop(get_auth_service, None)
    assert response.status_code == 429
