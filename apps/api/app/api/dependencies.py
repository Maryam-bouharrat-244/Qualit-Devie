from functools import lru_cache
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from app.services.geocoding.cache import InMemoryTTLCache
from app.services.geocoding.geoplateforme import GeoplateformeClient
from app.services.geocoding.schemas import GeocodingCandidate
from app.services.geocoding.service import GeocodingService
from app.services.geography.service import GeographyService
from app.services.indicators import IndicatorService
from app.services.locations import LocationService
from app.services.property_market import PropertyMarketService
from app.services.environment.service import EnvironmentService
from app.services.amenities.service import AmenityService
from app.services.reviews.service import ReviewService
from app.services.auth.service import AuthService, AuthenticatedActor, AuthenticationError

bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def get_geocoding_service() -> GeocodingService:
    settings = get_settings()
    return GeocodingService(
        client=GeoplateformeClient(
            api_url=settings.geocoding_api_url,
            timeout_seconds=settings.geocoding_timeout_seconds,
            result_limit=settings.geocoding_result_limit,
        ),
        query_cache=InMemoryTTLCache[str, list[GeocodingCandidate]](),
        selection_cache=InMemoryTTLCache[UUID, GeocodingCandidate](),
        cache_ttl_seconds=settings.geocoding_cache_ttl_seconds,
    )


@lru_cache
def get_geography_service() -> GeographyService:
    return GeographyService()


@lru_cache
def get_location_service() -> LocationService:
    return LocationService(get_geography_service())


@lru_cache
def get_indicator_service() -> IndicatorService:
    return IndicatorService()


@lru_cache
def get_property_market_service() -> PropertyMarketService:
    return PropertyMarketService()


@lru_cache
def get_environment_service() -> EnvironmentService:
    return EnvironmentService()


@lru_cache
def get_amenity_service() -> AmenityService:
    return AmenityService()


@lru_cache
def get_review_service() -> ReviewService:
    return ReviewService()


@lru_cache
def get_auth_service() -> AuthService:
    return AuthService()


async def get_bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication is required")
    return credentials.credentials


async def get_current_actor(
    token: str = Depends(get_bearer_token),
    service: AuthService = Depends(get_auth_service),
) -> AuthenticatedActor:
    try:
        return await service.actor_for_token(token)
    except AuthenticationError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session") from error


async def require_authenticated_actor(actor: AuthenticatedActor = Depends(get_current_actor)) -> AuthenticatedActor:
    return actor


async def require_moderator(actor: AuthenticatedActor = Depends(get_current_actor)) -> AuthenticatedActor:
    if actor.role != "moderator":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Moderator permission is required")
    return actor