from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    app_env: str = "development"
    postgres_host: str = "db"
    postgres_port: int = 5432
    postgres_db: str
    postgres_user: str
    postgres_password: str
    geocoding_api_url: str = "https://data.geopf.fr/geocodage/search"
    geocoding_timeout_seconds: float = Field(default=5.0, ge=1.0, le=30.0)
    geocoding_cache_ttl_seconds: int = Field(default=300, ge=10, le=3600)
    geocoding_result_limit: int = Field(default=5, ge=1, le=10)
    cors_origins: str = "http://localhost:3000"

    amenity_walking_speed_m_per_minute: float = Field(default=80.0, ge=30.0, le=120.0)
    amenity_summary_radius_m: int = Field(default=2000, ge=100, le=5000)
    amenity_nearby_default_radius_m: int = Field(default=500, ge=50, le=5000)
    amenity_nearby_max_radius_m: int = Field(default=5000, ge=100, le=20000)
    amenity_nearby_result_limit: int = Field(default=100, ge=1, le=500)
    auth_session_days: int = Field(default=14, ge=1, le=30)

    model_config = SettingsConfigDict(case_sensitive=False)

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def allowed_cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()