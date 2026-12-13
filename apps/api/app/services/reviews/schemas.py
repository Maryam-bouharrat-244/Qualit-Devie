from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

ReviewCategory = Literal[
    "atmosphere", "noise", "cleanliness", "perceived_safety", "transport", "shops",
    "green_spaces", "neighbourhood", "traffic", "parking", "family_life", "accessibility",
    "positive_points", "negative_points",
]
ResidenceStatus = Literal["resident", "former_resident", "worker", "visitor", "other"]
ReportReason = Literal["spam", "harassment", "personal_data", "illegal_content", "other"]


class CategoryRatingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_code: ReviewCategory
    rating: int = Field(ge=1, le=5)


class ReviewCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overall_rating: int = Field(ge=1, le=5)
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=20, max_length=4000)
    residence_status: ResidenceStatus
    category_ratings: list[CategoryRatingInput] = Field(default_factory=list, max_length=14)

    @field_validator("title", "body")
    @classmethod
    def require_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value.strip()

    @field_validator("category_ratings")
    @classmethod
    def require_unique_categories(cls, values: list[CategoryRatingInput]) -> list[CategoryRatingInput]:
        if len({value.category_code for value in values}) != len(values):
            raise ValueError("category ratings must be unique")
        return values


class ReportCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: ReportReason
    details: str | None = Field(default=None, max_length=1000)


class ReviewCategoryRating(BaseModel):
    category_code: ReviewCategory
    rating: int


class ReviewItem(BaseModel):
    id: UUID
    iris_code: str
    overall_rating: int
    title: str
    body: str
    residence_status: ResidenceStatus
    published_at: datetime
    category_ratings: list[ReviewCategoryRating]


class ReviewPage(BaseModel):
    items: list[ReviewItem]
    page: int
    page_size: int
    total: int


class RatingAverage(BaseModel):
    count: int
    average: float | None


class ReviewSummary(BaseModel):
    published_count: int
    overall_average: float | None
    rating_distribution: dict[int, int]
    categories: dict[str, RatingAverage]
    latest_published_at: datetime | None


class ReviewSubmission(BaseModel):
    id: UUID
    status: Literal["pending"]


ReviewStatus = Literal["pending", "published", "rejected", "hidden"]


class OwnReview(BaseModel):
    id: UUID
    iris_code: str
    title: str
    overall_rating: int
    status: ReviewStatus
    created_at: datetime
    published_at: datetime | None


class ModerationQueueItem(BaseModel):
    id: UUID
    iris_code: str
    title: str
    body: str
    overall_rating: int
    residence_status: ResidenceStatus
    status: ReviewStatus
    created_at: datetime
    report_count: int


class ModerationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["publish", "reject", "hide", "restore"]
    reason: str | None = Field(default=None, max_length=1000)