from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

AvailabilityStatus = Literal[
    "available",
    "not_available",
    "insufficient_data",
    "confidential",
    "not_applicable",
    "error",
]


@dataclass(frozen=True)
class EnvironmentalSource:
    code: str
    provider: str
    dataset_name: str
    source_url: str
    license: str
    reference_year: int


@dataclass(frozen=True)
class EnvironmentalObservation:
    category: str
    phenomenon: str
    indicator: str | None
    value: float | None
    text: str | None
    unit: str | None
    status: AvailabilityStatus
    data_quality: str | None
    observation_date: date | None
    period_start: date | None
    period_end: date | None
    method: str | None
    original_classification: str | None
    geometry_type: str
    distance_m: float | None
    source: EnvironmentalSource
    metadata: dict[str, Any]


@dataclass(frozen=True)
class EnvironmentSection:
    status: AvailabilityStatus
    observations: list[EnvironmentalObservation] = field(default_factory=list)


@dataclass(frozen=True)
class EnvironmentResult:
    latitude: float
    longitude: float
    air_quality: EnvironmentSection
    noise: EnvironmentSection
    natural_risks: EnvironmentSection
    technological_risks: EnvironmentSection