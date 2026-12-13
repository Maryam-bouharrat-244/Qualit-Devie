from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ProviderPointGeometry(BaseModel):
    type: Literal["Point"]
    coordinates: tuple[float, float]


class ProviderAddressProperties(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    label: str
    id: str | None = None
    ban_id: str | None = Field(default=None, alias="banId")
    housenumber: str | None = None
    street: str | None = None
    postcode: str | None = None
    city: str | None = None
    score: float | None = None
    legacy_score: float | None = Field(default=None, alias="_score")
    provider_type: str | None = Field(default=None, alias="_type")


class ProviderAddressFeature(BaseModel):
    type: Literal["Feature"]
    geometry: ProviderPointGeometry
    properties: ProviderAddressProperties


class ProviderFeatureCollection(BaseModel):
    type: Literal["FeatureCollection"]
    features: list[ProviderAddressFeature] = Field(default_factory=list)


class GeocodingCandidate(BaseModel):
    provider_id: str | None = None
    ban_id: str | None = None
    label: str
    house_number: str | None = None
    street_name: str | None = None
    postcode: str | None = None
    city: str | None = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    score: float | None = Field(default=None, ge=0, le=1)


class GeocodingResult(BaseModel):
    selection_id: UUID
    ban_id: str | None = None
    label: str
    house_number: str | None = None
    street_name: str | None = None
    postcode: str | None = None
    city: str | None = None
    latitude: float
    longitude: float
    score: float | None = None


class GeocodingSearchResponse(BaseModel):
    results: list[GeocodingResult]