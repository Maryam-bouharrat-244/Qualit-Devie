from dataclasses import dataclass, field
from datetime import date

CATEGORIES: tuple[str, ...] = (
    "transport",
    "education",
    "health",
    "food",
    "services",
    "leisure",
)

# Radii, in metres, for which proximity counts are reported.
SUMMARY_RADII_M: tuple[int, ...] = (300, 500, 1000, 2000)


@dataclass(frozen=True)
class AmenityItem:
    source: str
    source_id: str
    category: str
    subcategory: str
    name: str | None
    address: str | None
    postcode: str | None
    city: str | None
    latitude: float
    longitude: float
    distance_m: float
    walking_minutes: float | None
    website: str | None
    phone: str | None
    reference_date: date


@dataclass(frozen=True)
class SubcategorySummary:
    subcategory: str
    nearest_distance_m: float | None
    nearest_name: str | None
    nearest_walking_minutes: float | None
    counts_by_radius: dict[int, int]


@dataclass(frozen=True)
class CategorySummary:
    category: str
    status: str
    subcategories: list[SubcategorySummary] = field(default_factory=list)


@dataclass(frozen=True)
class AmenitiesResult:
    latitude: float
    longitude: float
    max_radius_m: int
    categories: list[CategorySummary]
