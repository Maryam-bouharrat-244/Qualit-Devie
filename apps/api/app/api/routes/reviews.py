from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from app.api.dependencies import get_review_service, require_authenticated_actor, require_moderator
from app.services.auth.service import AuthenticatedActor
from app.services.reviews.schemas import ModerationInput, ModerationQueueItem, OwnReview, ReportCreateInput, ReviewCreateInput, ReviewItem, ReviewPage, ReviewSubmission, ReviewSummary
from app.services.reviews.service import IrisNotFoundError, ModerationTransitionError, ReportDuplicateError, ReviewDuplicateError, ReviewNotFoundError, ReviewRateLimitError, ReviewService

router = APIRouter(prefix="/api/v1", tags=["reviews"])


@router.get("/iris/{iris_code}/reviews", response_model=ReviewPage)
async def list_reviews(
    iris_code: Annotated[str, Path(min_length=1, max_length=20)],
    service: Annotated[ReviewService, Depends(get_review_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
    category: Annotated[str | None, Query(max_length=50)] = None,
    rating: Annotated[int | None, Query(ge=1, le=5)] = None,
) -> ReviewPage:
    try:
        return await service.list_published(iris_code, page, page_size, category, rating)
    except IrisNotFoundError as error:
        raise HTTPException(status_code=404, detail="IRIS not found") from error


@router.get("/iris/{iris_code}/reviews/summary", response_model=ReviewSummary)
async def review_summary(iris_code: str, service: Annotated[ReviewService, Depends(get_review_service)]) -> ReviewSummary:
    try:
        return await service.summary(iris_code)
    except IrisNotFoundError as error:
        raise HTTPException(status_code=404, detail="IRIS not found") from error


@router.get("/reviews/{review_id}", response_model=ReviewItem)
async def get_review(review_id: UUID, service: Annotated[ReviewService, Depends(get_review_service)]) -> ReviewItem:
    try:
        return await service.get_published(str(review_id))
    except ReviewNotFoundError as error:
        raise HTTPException(status_code=404, detail="Review not found") from error


@router.post("/iris/{iris_code}/reviews", response_model=ReviewSubmission, status_code=status.HTTP_201_CREATED)
async def create_review(
    iris_code: str, payload: ReviewCreateInput,
    actor: Annotated[AuthenticatedActor, Depends(require_authenticated_actor)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> ReviewSubmission:
    try:
        return await service.create(iris_code, actor.id, payload)
    except IrisNotFoundError as error:
        raise HTTPException(status_code=404, detail="IRIS not found") from error
    except ReviewRateLimitError as error:
        raise HTTPException(status_code=429, detail="Review publication limit reached") from error
    except ReviewDuplicateError as error:
        raise HTTPException(status_code=409, detail="A similar recent review already exists") from error


@router.post("/reviews/{review_id}/reports", status_code=status.HTTP_204_NO_CONTENT)
async def report_review(
    review_id: UUID, payload: ReportCreateInput,
    actor: Annotated[AuthenticatedActor, Depends(require_authenticated_actor)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> None:
    try:
        await service.report(str(review_id), actor.id, payload)
    except ReviewNotFoundError as error:
        raise HTTPException(status_code=404, detail="Review not found") from error
    except ReportDuplicateError as error:
        raise HTTPException(status_code=409, detail="This review has already been reported") from error


@router.get("/me/reviews", response_model=list[OwnReview])
async def my_reviews(
    actor: Annotated[AuthenticatedActor, Depends(require_authenticated_actor)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> list[OwnReview]:
    return await service.list_own(actor.id)


@router.get("/moderation/reviews", response_model=list[ModerationQueueItem])
async def moderation_queue(
    actor: Annotated[AuthenticatedActor, Depends(require_moderator)],
    service: Annotated[ReviewService, Depends(get_review_service)],
    review_status: Annotated[Literal["pending", "published", "rejected", "hidden"], Query(alias="status")] = "pending",
) -> list[ModerationQueueItem]:
    del actor
    return await service.moderation_queue(review_status)


@router.post("/reviews/{review_id}/moderation", status_code=status.HTTP_204_NO_CONTENT)
async def moderate_review(
    review_id: UUID, payload: ModerationInput,
    actor: Annotated[AuthenticatedActor, Depends(require_moderator)],
    service: Annotated[ReviewService, Depends(get_review_service)],
) -> None:
    try:
        await service.moderate(str(review_id), actor.id, payload.action, payload.reason)
    except ReviewNotFoundError as error:
        raise HTTPException(status_code=404, detail="Review not found") from error
    except ModerationTransitionError as error:
        raise HTTPException(status_code=409, detail="Invalid moderation transition") from error