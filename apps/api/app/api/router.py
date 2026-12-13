from fastapi import APIRouter

from app.api.routes.geocoding import router as geocoding_router
from app.api.routes.geography import router as geography_router
from app.api.routes.health import router as health_router
from app.api.routes.indicators import router as indicators_router
from app.api.routes.locations import router as locations_router
from app.api.routes.property_market import router as property_market_router
from app.api.routes.environment import router as environment_router
from app.api.routes.amenities import router as amenities_router
from app.api.routes.reviews import router as reviews_router
from app.api.routes.auth import router as auth_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(geocoding_router)
api_router.include_router(geography_router)
api_router.include_router(locations_router)
api_router.include_router(indicators_router)
api_router.include_router(property_market_router)
api_router.include_router(environment_router)
api_router.include_router(amenities_router)
api_router.include_router(reviews_router)
api_router.include_router(auth_router)